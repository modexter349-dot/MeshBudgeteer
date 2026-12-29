"""Command line interface."""
import argparse, json, sys
from . import __version__
from .core import inspect, optimize, write_report, MeshBudgeteerError

def pretty(d):
    if 'before' not in d:
        print(f"Meshes: {d['mesh_objects']}  |  Triangles: {d['triangles']:,}  |  Vertices: {d['vertices']:,}")
        print(f"File size: {d['file_size_bytes']/1024:.1f} KiB  |  Textures: {d['texture_count']}")
        if d.get('external_resource_bytes'): print(f"Combined source + resources: {d['total_input_bytes']/1024:.1f} KiB")
        for t in d['textures']: print(f"  {t['name']}: {t['width']} x {t['height']}")
        if d['optimization_blockers']: print('Optimization currently blocked:\n  '+'\n  '.join(d['optimization_blockers']))
        return
    b,a=d['before'],d['after'];print(f"Saved: {d['output']}")
    if b.get('external_resource_bytes'): print(f"Combined source + resources: {b['total_input_bytes']/1024:.1f} KiB (main-file comparison below)")
    for label,key in [('Triangles','triangles'),('Vertices','vertices'),('Texture pixels','texture_pixels'),('Bytes','file_size_bytes')]:
        diff=(1-a[key]/b[key])*100 if b[key] else 0
        print(f'{label:15} {b[key]:>12,}  ->  {a[key]:>12,}  ({diff:+.1f}% reduction)')
    for t in d['textures_resized']: print(f"  {t['name']}: {t['from'][0]}x{t['from'][1]} -> {t['to'][0]}x{t['to'][1]}")
    print('Validated by re-importing the exported GLB.')
    for note in d['notes']: print('Note: '+note)

def main(argv=None):
    p=argparse.ArgumentParser(prog='meshbudgeteer',description='Local game asset optimizer • Blender-powered • offline')
    p.add_argument('--version',action='version',version=__version__)
    sub=p.add_subparsers(dest='command',required=True)
    for action in ('inspect','optimize'):
        c=sub.add_parser(action,help='Analyze source asset' if action=='inspect' else 'Export an optimized static GLB copy')
        c.add_argument('source'); c.add_argument('--blender',help='Path to Blender executable')
        c.add_argument('--json',action='store_true',help='Emit machine-readable report')
        c.add_argument('--report',help='Write report to a new JSON file')
        if action=='optimize':
            c.add_argument('output'); c.add_argument('--mesh-ratio',type=float,default=.6)
            c.add_argument('--texture-size',type=int,default=1024)
    sub.add_parser('gui',help='Open local desktop GUI')
    a=p.parse_args(argv)
    if a.command=='gui':
        from .gui import launch;launch();return 0
    try:
        if a.command=='inspect': result=inspect(a.source,blender=a.blender)
        else: result=optimize(a.source,a.output,mesh_ratio=a.mesh_ratio,texture_size=a.texture_size,blender=a.blender)
        if a.report: write_report(result,a.report)
        if a.json: print(json.dumps(result,indent=2,ensure_ascii=False))
        else: pretty(result)
        return 0
    except (MeshBudgeteerError,OSError,ValueError) as e:
        print('MeshBudgeteer: '+str(e),file=sys.stderr);return 2
