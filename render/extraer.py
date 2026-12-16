"""Saca de tu Portal 2 los modelos y texturas que hacen falta, en ./mod."""
import os, re, sys
from pathlib import Path
import vpk

def portal2():
    """Carpeta del juego: la de PORTAL2, o la primera biblioteca de Steam que lo tenga."""
    if os.environ.get('PORTAL2'): sitios = [Path(os.environ['PORTAL2'])]
    else:
        casa, sitios = Path.home(), []
        for s in (casa/'.local/share/Steam', casa/'.steam/steam', casa/'.var/app/com.valvesoftware.Steam/.local/share/Steam'):
            v = s/'steamapps/libraryfolders.vdf'
            otras = re.findall(r'"path"\s+"([^"]+)"', v.read_text(errors='replace')) if v.exists() else []
            sitios += [Path(x)/'steamapps/common/Portal 2' for x in (str(s), *otras)]
    for p in sitios:
        if (p/'portal2/pak01_dir.vpk').exists(): return p
    sys.exit('No encuentro Portal 2. Instálalo en Steam, o di dónde está: PORTAL2="/ruta/a/Portal 2"')

if __name__ == '__main__':
    j = portal2()
    if '--donde' in sys.argv: print(j); sys.exit()
    QUIERO = re.compile(r'(models|materials/models)/npcs/(glados/|personality_sphere/personality_sphere)|materials/models/npcs/personality_sphere/'
                        r'|models/weapons/v_portalgun\.|materials/models/weapons/v_models/v_portalgun/|materials/signage/signage_overlay_cake\.vtf')
    for n, e in vpk.indice(str(j/'portal2/pak01_dir.vpk')):
        if not QUIERO.match(n) or not n.endswith(('.mdl', '.vvd', '.vtx', '.vtf', '.vmt')) or n.endswith('.vtx') and '.dx90' not in n: continue
        os.makedirs('mod/' + os.path.dirname(n), exist_ok=True); open('mod/' + n, 'wb').write(vpk.leer(e))
