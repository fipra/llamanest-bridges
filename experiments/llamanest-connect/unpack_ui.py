"""Verify the pinned, public compiled UI before including it in a package."""
import hashlib
from pathlib import Path, PurePosixPath
import sys
import zipfile


def unpack(source, destination, expected):
    if hashlib.sha256(Path(source).read_bytes()).hexdigest() != expected:
        raise ValueError('UI archive SHA-256 mismatch')
    with zipfile.ZipFile(source) as archive:
        members=archive.infolist()
        if len(members)>5000 or sum(item.file_size for item in members)>500*1024**2:
            raise ValueError('UI archive exceeds package limits')
        for item in members:
            name=PurePosixPath(item.filename.replace('\\','/'))
            if name.is_absolute() or '..' in name.parts or ':' in item.filename or (item.external_attr>>16)&0o170000==0o120000:
                raise ValueError('Unsafe UI archive member')
        names={item.filename for item in members}
        if 'index.html' not in names or not any(name.startswith('assets/') for name in names):
            raise ValueError('Incomplete UI archive')
        archive.extractall(destination)


if __name__=='__main__':
    unpack(*sys.argv[1:])
