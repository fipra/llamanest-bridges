// The model engine receives stdin/stdout, not a network capability.
// No fallback to an unrestricted process is permitted on sandbox failure.
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace fs = std::filesystem;

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <userenv.h>
#include <aclapi.h>
#include <sddl.h>
#include <objbase.h>

static void check(DWORD error, const char* operation) {
    if (error != ERROR_SUCCESS)
        throw std::runtime_error(std::string(operation) + " failed (" + std::to_string(error) + ")");
}

struct Container {
    std::wstring name;
    PSID sid = nullptr;
    std::vector<std::wstring> grants;

    Container() {
        GUID id;
        if (FAILED(CoCreateGuid(&id))) throw std::runtime_error("Cannot create sandbox identity");
        wchar_t text[40];
        StringFromGUID2(id, text, 40);
        name = L"LlamaNest.Engine." + std::wstring(text + 1, 36);
        HRESULT result = CreateAppContainerProfile(name.c_str(), L"LlamaNest engine",
            L"Local model inference without network capabilities", nullptr, 0, &sid);
        if (FAILED(result)) throw std::runtime_error("Cannot create network-isolated AppContainer");
    }

    void access(const std::wstring& path, ACCESS_MODE mode) {
        PACL old_acl = nullptr, new_acl = nullptr;
        PSECURITY_DESCRIPTOR descriptor = nullptr;
        check(GetNamedSecurityInfoW(path.c_str(), SE_FILE_OBJECT, DACL_SECURITY_INFORMATION,
            nullptr, nullptr, &old_acl, nullptr, &descriptor), "Read sandbox file permissions");
        EXPLICIT_ACCESSW entry{};
        entry.grfAccessPermissions = GENERIC_READ | GENERIC_EXECUTE;
        entry.grfAccessMode = mode;
        entry.grfInheritance = NO_INHERITANCE;
        entry.Trustee.TrusteeForm = TRUSTEE_IS_SID;
        entry.Trustee.TrusteeType = TRUSTEE_IS_UNKNOWN;
        entry.Trustee.ptstrName = static_cast<LPWSTR>(sid);
        DWORD result = SetEntriesInAclW(1, &entry, old_acl, &new_acl);
        if (result == ERROR_SUCCESS)
            result = SetNamedSecurityInfoW(const_cast<LPWSTR>(path.c_str()), SE_FILE_OBJECT,
                DACL_SECURITY_INFORMATION, nullptr, nullptr, new_acl, nullptr);
        if (new_acl) LocalFree(new_acl);
        LocalFree(descriptor);
        check(result, "Set sandbox file permissions");
    }

    void read(const fs::path& path) {
        DWORD flags = GetFileAttributesW(path.c_str());
        if (flags == INVALID_FILE_ATTRIBUTES || (flags & FILE_ATTRIBUTE_REPARSE_POINT))
            throw std::runtime_error("Sandbox paths must exist and must not be reparse points");
        access(path.wstring(), GRANT_ACCESS);
        grants.push_back(path.wstring());
    }

    ~Container() {
        // Remove only this unique SID's entries, preserving concurrent ACL edits.
        for (auto i = grants.rbegin(); i != grants.rend(); ++i) {
            try { access(*i, REVOKE_ACCESS); }
            catch (...) { std::cerr << "Could not remove an obsolete sandbox read permission\n"; }
        }
        if (sid) FreeSid(sid);
        if (!name.empty()) DeleteAppContainerProfile(name.c_str());
    }
};

static std::wstring quote(const std::wstring& value) {
    std::wstring result = L"\"";
    size_t slashes = 0;
    for (wchar_t c : value) {
        if (c == L'\\') { ++slashes; continue; }
        result.append(slashes * (c == L'"' ? 2 : 1), L'\\');
        slashes = 0;
        if (c == L'"') result += L'\\';
        result += c;
    }
    result.append(slashes * 2, L'\\');
    return result + L'"';
}

static int launch(int argc, wchar_t** argv) {
    wchar_t module[32768];
    DWORD length = GetModuleFileNameW(nullptr, module, 32768);
    if (!length || length >= 32768) throw std::runtime_error("Cannot locate guarded engine");
    fs::path directory = fs::path(module).parent_path();
    fs::path engine = directory / L"qwen36.exe";
    Container container;
    container.read(directory);
    container.read(engine);
    for (const auto& entry : fs::directory_iterator(directory)) {
        if (entry.path().extension() == L".dll") container.read(entry.path());
    }
    const wchar_t* model = _wgetenv(L"SNAP");
    if (!model || !*model) throw std::runtime_error("Missing model directory for sandbox");
    fs::path model_path = fs::absolute(model);
    container.read(model_path);
    for (const auto& entry : fs::directory_iterator(model_path)) {
        auto extension = entry.path().extension();
        if (extension == L".json" || extension == L".safetensors") container.read(entry.path());
    }

    SECURITY_CAPABILITIES capabilities{};
    capabilities.AppContainerSid = container.sid;
    // No internetClient, privateNetworkClientServer or other network capability.
    SIZE_T size = 0;
    InitializeProcThreadAttributeList(nullptr, 3, 0, &size);
    std::vector<unsigned char> storage(size);
    auto attributes = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(storage.data());
    if (!InitializeProcThreadAttributeList(attributes, 3, 0, &size))
        check(GetLastError(), "Initialize sandbox attributes");
    struct AttributeCleanup {
        LPPROC_THREAD_ATTRIBUTE_LIST value;
        ~AttributeCleanup() { DeleteProcThreadAttributeList(value); }
    } attribute_cleanup{attributes};
    if (!UpdateProcThreadAttribute(attributes, 0, PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES,
            &capabilities, sizeof(capabilities), nullptr, nullptr))
        check(GetLastError(), "Set sandbox capabilities");
    // Some Windows firewall rules permit particular system executables even
    // inside an AppContainer. Forbid spawning them (or any other child).
    DWORD child_policy = PROCESS_CREATION_CHILD_PROCESS_RESTRICTED;
    if (!UpdateProcThreadAttribute(attributes, 0, PROC_THREAD_ATTRIBUTE_CHILD_PROCESS_POLICY,
            &child_policy, sizeof(child_policy), nullptr, nullptr))
        check(GetLastError(), "Disable engine child process creation");

    STARTUPINFOEXW startup{};
    startup.StartupInfo.cb = sizeof(startup);
    startup.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
    startup.StartupInfo.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    startup.StartupInfo.hStdOutput = GetStdHandle(STD_OUTPUT_HANDLE);
    startup.StartupInfo.hStdError = GetStdHandle(STD_ERROR_HANDLE);
    startup.lpAttributeList = attributes;
    std::vector<HANDLE> handles;
    for (HANDLE handle : {startup.StartupInfo.hStdInput, startup.StartupInfo.hStdOutput, startup.StartupInfo.hStdError}) {
        if (!handle || handle == INVALID_HANDLE_VALUE) throw std::runtime_error("Missing engine pipe");
        bool duplicate = false;
        for (HANDLE existing : handles) if (existing == handle) duplicate = true;
        if (!duplicate) handles.push_back(handle);
        if (!SetHandleInformation(handle, HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT))
            check(GetLastError(), "Make engine pipe inheritable");
    }
    if (!UpdateProcThreadAttribute(attributes, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST,
            handles.data(), handles.size() * sizeof(HANDLE), nullptr, nullptr))
        check(GetLastError(), "Restrict inherited engine handles");

    HANDLE job = CreateJobObjectW(nullptr, nullptr);
    if (!job) check(GetLastError(), "Create sandbox job");
    struct JobCleanup { HANDLE value; ~JobCleanup() { CloseHandle(value); } } job_cleanup{job};
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits{};
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (!SetInformationJobObject(job, JobObjectExtendedLimitInformation, &limits, sizeof(limits)))
        check(GetLastError(), "Set sandbox lifetime");

    // The local API key belongs to the HTTP broker, never to the engine.
    SetEnvironmentVariableW(L"COLI_API_KEY", nullptr);
    std::wstring command = quote(engine.wstring());
    for (int i = 1; i < argc; ++i) command += L" " + quote(argv[i]);
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(engine.c_str(), command.data(), nullptr, nullptr, TRUE,
            EXTENDED_STARTUPINFO_PRESENT | CREATE_SUSPENDED | CREATE_NO_WINDOW,
            nullptr, directory.c_str(), &startup.StartupInfo, &process))
        check(GetLastError(), "Launch network-isolated engine");
    if (!AssignProcessToJobObject(job, process.hProcess)) {
        DWORD error = GetLastError();
        TerminateProcess(process.hProcess, 125);
        CloseHandle(process.hThread); CloseHandle(process.hProcess);
        check(error, "Contain engine process tree");
    }
    if (ResumeThread(process.hThread) == static_cast<DWORD>(-1)) {
        TerminateProcess(process.hProcess, 125);
        CloseHandle(process.hThread); CloseHandle(process.hProcess);
        throw std::runtime_error("Cannot start isolated engine");
    }
    CloseHandle(process.hThread);
    WaitForSingleObject(process.hProcess, INFINITE);
    DWORD code = 125;
    GetExitCodeProcess(process.hProcess, &code);
    // Kill remaining descendants before revoking their model-read permission.
    TerminateJobObject(job, code);
    CloseHandle(process.hProcess);
    return static_cast<int>(code);
}

int wmain(int argc, wchar_t** argv) {
    try { return launch(argc, argv); }
    catch (const std::exception& error) {
        std::cerr << "LlamaNest: engine isolation failed; inference was not started: " << error.what() << '\n';
        return 125;
    }
}
#else
#include <cstdlib>
#include <unistd.h>
#ifdef __APPLE__
#include <sandbox.h>
#include <mach-o/dyld.h>
#endif

int main(int argc, char** argv) {
#ifdef __APPLE__
    char executable[32768];
    uint32_t size = sizeof(executable);
    if (_NSGetExecutablePath(executable, &size) != 0) return 125;
    auto engine = fs::canonical(executable).parent_path() / "qwen36";
    char* error = nullptr;
    if (sandbox_init(kSBXProfileNoInternet, SANDBOX_NAMED, &error) != 0) {
        std::cerr << "LlamaNest: engine isolation failed; inference was not started\n";
        sandbox_free_error(error);
        return 125;
    }
    unsetenv("COLI_API_KEY");
    std::string path = engine.string();
    std::vector<char*> arguments{path.data()};
    for (int i = 1; i < argc; ++i) arguments.push_back(argv[i]);
    arguments.push_back(nullptr);
    execv(path.c_str(), arguments.data());
    std::cerr << "LlamaNest: cannot execute isolated engine\n";
#else
    std::cerr << "LlamaNest: no supported engine isolation on this platform\n";
#endif
    return 125;
}
#endif
