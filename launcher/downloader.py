
import hashlib
import urllib.request
from pathlib import Path


def download_file(url, destination, expected_sha1=None):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "EXPOSED-LAUNCHER"}
    )

    sha1 = hashlib.sha1()

    with urllib.request.urlopen(request, timeout=60) as response:
        with open(destination, "wb") as output:
            while True:
                chunk = response.read(1024 * 1024)

                if not chunk:
                    break

                output.write(chunk)
                sha1.update(chunk)

    if expected_sha1 and sha1.hexdigest() != expected_sha1:
        destination.unlink(missing_ok=True)
        raise ValueError("SHA-1 файла не совпадает!")

    return destination
