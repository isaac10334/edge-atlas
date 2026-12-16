"""Open the local viewer without restoring or touching the user's main Edge profile."""
import http.client, json, os, pathlib, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[1]
PORT = int(os.environ.get('EDGE_ATLAS_PORT', '5178'))
URL = f'http://127.0.0.1:{PORT}'


def ready():
    # A fresh installation has no inventory. Probe the service, not private data.
    connection = http.client.HTTPConnection('127.0.0.1', PORT, timeout=2)
    try:
        connection.request('GET', '/api/health')
        response = connection.getresponse()
        return response.status == 200 and json.loads(response.read(1024)) == {'service': 'edge-atlas'}
    except (OSError, http.client.HTTPException, ValueError):
        return False
    finally:
        connection.close()


def main():
    if not ready():
        subprocess.Popen([sys.executable, str(ROOT/'scripts'/'server.py')], cwd=ROOT,
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
        for _ in range(40):
            if ready():
                break
            time.sleep(.25)
        else:
            raise SystemExit(f'Server did not start. Check the Edge Atlas server console (port {PORT}).')
    edge = pathlib.Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)'))/'Microsoft'/'Edge'/'Application'/'msedge.exe'
    if not edge.is_file():
        raise SystemExit('Microsoft Edge executable not found.')
    subprocess.Popen([str(edge), '--user-data-dir='+str(ROOT/'viewer-browser'), '--no-first-run',
                      '--no-default-browser-check', '--app='+URL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('Opened Edge Atlas at '+URL+' using an isolated viewer browser profile.')


if __name__ == '__main__':
    main()
