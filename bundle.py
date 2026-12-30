"""Build a self-contained dashboard. No server, network requests or analytics."""
from base64 import b64encode
import json
from pathlib import Path
WEB = Path(__file__).resolve().parent/'web'

def uri(file,kind):
    return 'data:'+kind+';base64,'+b64encode(file.read_bytes()).decode('ascii')

def inline(obj):
    return json.dumps(obj,separators=(',',':')).replace('<',r'\u003c')

def bundle(dest):
    files=['results.json','news.json','lab.json','finbert.json','walk.json','targets.json']
    d = [json.loads((WEB/name).read_text()) for name in files]
    logos = {f.stem:uri(f,'image/png') for f in (WEB/'logos').glob('*.png')}
    css = (WEB/'style.css').read_text().replace('inter.woff2',uri(WEB/'inter.woff2','font/woff2'))
    html=(WEB/'index.html').read_text().replace('"mark.svg"','"'+uri(WEB/'mark.svg','image/svg+xml')+'"')
    html=html.replace('<link rel="stylesheet" href="style.css">','<style>'+css+'</style>')
    html=html.replace('<script src="simulation.js"></script>', '<script>window.STRATA='+inline(d)+';window.LOGOS='+inline(logos)+';</script>\n<script>'+(WEB/'simulation.js').read_text()+'</script>')
    html=html.replace('<script src="app.js"></script>', '<script>'+(WEB/'app.js').read_text()+'</script>')
    for file,tag,template in [('forward27.js','script','<script src="forward27.js"></script>'),
                               ('phase3.js','script','<!-- bundle phase3 -->'),
                               ('phase4.js','script','<!-- bundle phase4 -->'),
                               ('phase5.js','script','<!-- bundle phase5 -->'),
                               ('desk.js','script','<!-- bundle desk -->'),
                               ('phase2.js','script','<!-- bundle phase2 -->'),
                               ('frequency.js','script','<!-- bundle frequency -->'),
                               ('campaign.js','script','<!-- bundle campaign -->'),
                               ('lab.css','style','<link rel="stylesheet" href="lab.css">'),
                               ('lab.js','script','<script src="lab.js"></script>')]:
        html=html.replace(template,'<'+tag+'>'+(WEB/file).read_text()+'</'+tag+'>')
    dest.write_text(html+'\n<!-- Inter font license\n'+(WEB/'OFL.txt').read_text()+'\n-->\n')
    print(dest, dest.stat().st_size)

if __name__=='__main__':
    bundle(WEB.parent/'Strata.html')
