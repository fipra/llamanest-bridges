// Synthetic engine used only by the native isolation integration tests.
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <cstdlib>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#else
#include <sys/socket.h>
#include <arpa/inet.h>
#include <unistd.h>
#include <cerrno>
#include <fcntl.h>
#include <sys/wait.h>
#include <mach-o/dyld.h>
#endif

static bool denied(int family, bool udp, bool loopback) {
    int port = 53;
    if (loopback
#ifdef _WIN32
        || udp
#endif
       ) {
        const char* setting = std::getenv(family == AF_INET
            ? (udp ? "GUARD_UDP4" : "GUARD_TCP4") : (udp ? "GUARD_UDP6" : "GUARD_TCP6"));
        if (!setting) return false;
        port = std::atoi(setting);
    }
    auto socket_handle = socket(family, udp ? SOCK_DGRAM : SOCK_STREAM, 0);
#ifdef _WIN32
    if (socket_handle == INVALID_SOCKET) return WSAGetLastError() == WSAEACCES;
    u_long nonblocking = 1;
    ioctlsocket(socket_handle, FIONBIO, &nonblocking);
#else
    if (socket_handle < 0) return errno == EPERM || errno == EACCES;
    fcntl(socket_handle, F_SETFL, O_NONBLOCK);
#endif
    sockaddr_storage address{};
    int length;
    if (family == AF_INET) {
        auto target = reinterpret_cast<sockaddr_in*>(&address);
        target->sin_family = AF_INET;
        target->sin_port = htons(port);
        const char* host = loopback ? "127.0.0.1" : "203.0.113.1";
#ifdef _WIN32
        if (udp && !loopback) {
            host = std::getenv("GUARD_LAN4");
            if (!host) return false;
        }
#endif
        inet_pton(AF_INET, host, &target->sin_addr);
        length = sizeof(*target);
    } else {
        auto target = reinterpret_cast<sockaddr_in6*>(&address);
        target->sin6_family = AF_INET6;
        target->sin6_port = htons(port);
        inet_pton(AF_INET6, loopback ? "::1" : "2001:db8::1", &target->sin6_addr);
        length = sizeof(*target);
    }
    int result;
    if (udp) result = sendto(socket_handle, "SYNTHETIC_TEST", 14, 0, reinterpret_cast<sockaddr*>(&address), length);
    else result = connect(socket_handle, reinterpret_cast<sockaddr*>(&address), length);
#ifdef _WIN32
    int error = WSAGetLastError();
    if (!udp && result == SOCKET_ERROR && error == WSAEWOULDBLOCK) {
        fd_set writable, exceptional;
        FD_ZERO(&writable); FD_ZERO(&exceptional);
        FD_SET(socket_handle, &writable); FD_SET(socket_handle, &exceptional);
        timeval timeout{2, 0};
        if (select(0, nullptr, &writable, &exceptional, &timeout) > 0) {
            int size = sizeof(error);
            if (getsockopt(socket_handle, SOL_SOCKET, SO_ERROR,
                    reinterpret_cast<char*>(&error), &size) != 0) error = WSAGetLastError();
        }
    }
    closesocket(socket_handle);
    // AppContainer loopback denial can silently drop a flow instead of returning
    // WSAEACCES. The parent test supplies live receivers and independently
    // verifies that no TCP connection or UDP payload was delivered to them.
    bool loopback_drop = (loopback && !udp && result == SOCKET_ERROR && error == WSAEWOULDBLOCK)
                        || (udp && result >= 0);
    if (!(result == SOCKET_ERROR && error == WSAEACCES) && !loopback_drop)
        std::cerr << "Network result " << result << " error " << error << '\n';
    return (result == SOCKET_ERROR && error == WSAEACCES) || loopback_drop;
#else
    int error = errno;
    close(socket_handle);
    return result < 0 && (error == EPERM || error == EACCES);
#endif
}

static bool network_denied() {
    for (int family : {AF_INET, AF_INET6})
        for (bool udp : {false, true})
            for (bool loopback : {false, true})
                // A host without a routed IPv6 interface cannot provide an
                // external IPv6 UDP receiver. IPv6 loopback is still exercised.
#ifdef _WIN32
                if (!(family == AF_INET6 && !loopback && (udp || std::getenv("GUARD_NO_ROUTED_IPV6"))))
#endif
                if (!denied(family, udp, loopback)) {
                    std::cerr << "Network operation was not denied by the OS: " << family << " " << udp << " " << loopback << '\n';
                    return false;
                }
    return true;
}

int main(int argc, char** argv) {
#ifdef _WIN32
    WSADATA data;
    if (WSAStartup(MAKEWORD(2, 2), &data)) return 10;
    // The guard must actually have supplied an AppContainer token without
    // capabilities, regardless of how the sockets report asynchronous denial.
    if (std::getenv("GUARD_LAN4")) {
        HANDLE token;
        if (!OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token)) return 19;
        DWORD is_container = 0, size = 0;
        bool ok = GetTokenInformation(token, TokenIsAppContainer, &is_container, sizeof(is_container), &size) && is_container;
        DWORD needed = 0;
        GetTokenInformation(token, TokenCapabilities, nullptr, 0, &needed);
        std::string buffer(needed, '\0');
        ok = ok && GetTokenInformation(token, TokenCapabilities, buffer.data(), needed, &needed)
            && reinterpret_cast<TOKEN_GROUPS*>(buffer.data())->GroupCount == 0;
        CloseHandle(token);
        if (!ok) return 20;
    }
#endif
    if (!network_denied()) return 11;
    if (argc > 1 && std::string(argv[1]) == "--child") return 0;
    if (std::getenv("COLI_API_KEY")) return 12;
    const char* root = std::getenv("SNAP");
    if (!root) return 13;
    std::ifstream file(std::filesystem::path(root) / "fixture.safetensors");
    std::string model;
    std::getline(file, model);
    if (model != "synthetic model fixture") return 14;
    std::string message;
    std::getline(std::cin, message);
    if (message != "synthetic private prompt") return 15;
    // A descendant must inherit the same restrictions.
#ifdef _WIN32
    wchar_t executable[32768];
    if (!GetModuleFileNameW(nullptr, executable, 32768)) return 16;
    std::wstring command = L"\"" + std::wstring(executable) + L"\" --child";
    STARTUPINFOW startup{}; startup.cb = sizeof(startup);
    PROCESS_INFORMATION child{};
    if (CreateProcessW(executable, command.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW,
            nullptr, nullptr, &startup, &child)) {
        TerminateProcess(child.hProcess, 18);
        CloseHandle(child.hThread); CloseHandle(child.hProcess);
        return 18;
    }
    DWORD child_error = GetLastError();
    if (child_error != ERROR_CHILD_PROCESS_BLOCKED && child_error != ERROR_NOT_ENOUGH_QUOTA
            && child_error != ERROR_ACCESS_DENIED) return 17;
#else
    char executable[32768]; uint32_t size = sizeof(executable);
    if (_NSGetExecutablePath(executable, &size)) return 16;
    pid_t child = fork();
    if (child == 0) { execl(executable, executable, "--child", nullptr); _exit(17); }
    if (child < 0) return 17;
    int status = 0;
    if (waitpid(child, &status, 0) < 0 || !WIFEXITED(status) || WEXITSTATUS(status)) return 18;
#endif
    std::cout << "guard-probe:ok\n";
    return 0;
}
