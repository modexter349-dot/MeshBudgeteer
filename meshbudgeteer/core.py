"""Public API; uses only Python's standard library and local Blender."""
from __future__ import annotations
import json, os, shutil, subprocess, tempfile
from .gltf import check_input, GltfError
from urllib.parse import unquote
from pathlib import Path

INPUT_EXTENSIONS = {'.glb', '.gltf', '.blend'}

class MeshBudgeteerError(RuntimeError):
    pass

def locate_blender(explicit=None):
    path = explicit or os.environ.get('MESHBUDGETEER_BLENDER') or shutil.which('blender')
    if not path:
        raise MeshBudgeteerError('Blender not found. Configure --blender or MESHBUDGETEER_BLENDER; Blender 4.3+ is recommended.')
    path = shutil.which(os.fspath(path)) or os.fspath(path)
    if not Path(path).is_file():
        raise MeshBudgeteerError(f'Blender executable was not found: {path}')
    return path

def input_path(source):
    p = Path(source).expanduser().resolve()
    if p.suffix.lower() not in INPUT_EXTENSIONS or not p.is_file():
        raise MeshBudgeteerError('Input must be an existing .glb, .gltf or .blend file.')
    return p

def output_path(source, destination):
    p = Path(destination).expanduser().absolute()
    if p.suffix.lower() != '.glb':
        raise MeshBudgeteerError('Output must have the .glb extension.')
    if p.resolve() == source or p.exists() or p.is_symlink():
        raise MeshBudgeteerError('Refusing to overwrite an existing file or the source. Pick a new filename.')
    if not p.parent.is_dir():
        raise MeshBudgeteerError('The destination folder must already exist.')
    return p

def run_worker(job, blender=None, timeout=600):
    executable = locate_blender(blender)
    worker = Path(__file__).with_name('worker.py').resolve()
    with tempfile.TemporaryDirectory(prefix='meshbudgeteer-job-') as d:
        req, res = Path(d)/'request.json', Path(d)/'result.json'
        req.write_text(json.dumps(job), encoding='utf-8')
        args = [executable,'--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',str(worker),'--',str(req),str(res)]
        try:
            proc = subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise MeshBudgeteerError(f'Blender could not finish: {e}') from e
        if res.is_file():
            info = json.loads(res.read_text(encoding='utf-8'))
            if info.get('error'):
                raise MeshBudgeteerError(info['error'])
            if proc.returncode == 0:
                return info
        raise MeshBudgeteerError('Blender failed to return a result.\n'+(proc.stderr+'\n'+proc.stdout)[-2500:])

def preflight(source, optimizing=False):
    if source.suffix.lower() in {'.gltf','.glb'}:
        try: doc=check_input(source, optimizing)
        except GltfError as e: raise MeshBudgeteerError(str(e)) from e
        resources=set()
        for group in ('buffers','images'):
            for item in doc.get(group,[]):
                uri=item.get('uri')
                if uri and not uri.startswith('data:'): resources.add((source.parent/unquote(uri).replace('\\','/')).resolve())
        return sum(f.stat().st_size for f in resources)
    return 0

def inspect(source, *, blender=None, timeout=600):
    source = input_path(source); external=preflight(source)
    result=run_worker({'operation':'inspect','source':str(source)}, blender, timeout)
    result['external_resource_bytes']=external
    result['total_input_bytes']=result['file_size_bytes']+external
    return result

def optimize(source, destination, *, mesh_ratio=.6, texture_size=1024, blender=None, timeout=600):
    source = input_path(source); dest = output_path(source, destination); external=preflight(source, True)
    if not 0.05 <= mesh_ratio <= 1:
        raise MeshBudgeteerError('Mesh ratio must be 0.05 to 1.0 (1.0 preserves original triangle topology).')
    if isinstance(texture_size, bool) or not isinstance(texture_size, int) or not 1 <= texture_size <= 8192:
        raise MeshBudgeteerError('Texture maximum must be an integer from 1 to 8192 pixels.')
    with tempfile.TemporaryDirectory(prefix='.meshbudgeteer-output-',dir=dest.parent) as temp:
        candidate = Path(temp)/'result.glb'
        result = run_worker({'operation':'optimize','source':str(source),'destination':str(candidate),'mesh_ratio':mesh_ratio,'texture_size':texture_size}, blender, timeout)
        if not candidate.is_file() or candidate.stat().st_size < 24:
            raise MeshBudgeteerError('No valid optimized output was produced; nothing was saved.')
        # Exclusive destination allocation; no overwrite, even if a concurrent process created the destination.
        try:
            os.link(candidate, dest)
        except OSError as e:
            # Filesystems without a hardlink API can still deliver exclusively.
            if dest.exists() or dest.is_symlink():
                raise MeshBudgeteerError('Destination already exists. Nothing was overwritten.') from e
            created = False
            try:
                with dest.open('xb') as out:
                    created = True
                    with candidate.open('rb') as src: shutil.copyfileobj(src,out)
            except OSError as write_error:
                if created: dest.unlink(missing_ok=True)
                raise MeshBudgeteerError(f'Could not create the destination: {write_error}') from write_error
        result['output'] = str(dest)
        result['before']['external_resource_bytes']=external
        result['before']['total_input_bytes']=result['before']['file_size_bytes']+external
        result['after']['file_size_bytes'] = dest.stat().st_size
        return result

def write_report(report, path):
    with Path(path).expanduser().open('x',encoding='utf-8') as f:
        json.dump(report,f,indent=2,ensure_ascii=False);f.write('\n')
