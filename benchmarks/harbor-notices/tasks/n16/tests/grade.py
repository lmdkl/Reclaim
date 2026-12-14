import json,re
from pathlib import Path
def check(t,output):
    numbers={round(float(n.replace(',','')),2) for n in re.findall(r'(?<![\d.])\d+(?:,\d{3})*(?:\.\d+)?',output['reply'])}
    checks=dict(approval=sorted(output['approve'])==sorted(t['approve']),
                amounts=all(float(n) in numbers for n in t['amounts']),
                sms=0<len(output['reply'].strip())<=400)
    if 'references' in t:
        checks['references']=all(re.search(r'(?<![A-Z0-9])'+re.escape(ref)+r'(?![A-Z0-9])',output['reply'].upper()) for ref in t['references'])
    return checks

out=Path('/logs/verifier')
key=json.loads(Path('/tests/key.json').read_text())
try:
    ans=json.loads(Path('/home/worker/answers.json').read_text())
    assert isinstance(ans,list) and len(ans)==len(key)
    assert all(isinstance(x['approve'],list) and isinstance(x['reply'],str) for x in ans)
    checks=[check(t,o) for t,o in zip(key,ans)]
except (AssertionError,ValueError,KeyError,TypeError,OSError):
    checks=[{'format':False}]
(out/'checks.json').write_text(json.dumps(checks))
(out/'reward.json').write_text(json.dumps({'reward':int(all(all(c.values()) for c in checks))}))
