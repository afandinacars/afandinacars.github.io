"""After a site update: tells the Worker which cars' prices dropped (store/drops.json, written by build_static.py) so it
e-mails the customers who asked to be told. Usage: price_mail.py <repo>. Needs a pass (admin_job.ticket pushes one to main).
Does nothing when the file is empty or the mail service is off; never fails the update."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import admin_job

def main(repo):
    f = os.path.join(repo, 'store', 'drops.json')
    if not os.path.exists(f):
        print('price mail: no drops file'); return
    d = json.load(open(f, encoding='utf-8'))
    if not d.get('drops'):
        print('price mail: no drops'); return
    nonce = admin_job.ticket(repo)
    st, _, body = admin_job.call('POST', '/admin-job/drops', nonce, json.dumps({'drops': d['drops']}).encode('utf-8'), {'content-type': 'application/json'})
    print('price mail:', st, body[:200].decode('utf-8', 'replace'))

if __name__ == '__main__':
    try: main(sys.argv[1] if len(sys.argv) > 1 else '.')
    except SystemExit as e: print('price mail skipped:', e)
    except Exception as e: print('price mail skipped:', e)
