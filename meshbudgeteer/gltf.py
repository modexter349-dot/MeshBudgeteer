"""Preflight: reject untrusted external paths and unsupported glTF operations."""
from pathlib import Path
from urllib.parse import unquote, urlsplit
import json, struct

class GltfError(ValueError):
    pass

def load_document(path):
    path=Path(path)
    if path.suffix.lower()=='.glb':
        data=path.read_bytes()
        if len(data)<20: raise GltfError('Truncated GLB header.')
        magic,version,length=struct.unpack_from('<4sII',data)
        if magic!=b'glTF' or version!=2 or length!=len(data): raise GltfError('Invalid GLB header or length.')
        n,typ=struct.unpack_from('<II',data,12)
        if typ!=0x4e4f534a or n>len(data)-20: raise GltfError('Invalid GLB JSON chunk.')
        try: return json.loads(data[20:20+n])
        except Exception as e: raise GltfError('Invalid GLB JSON.') from e
    try: return json.loads(path.read_text(encoding='utf-8-sig'))
    except Exception as e: raise GltfError('Invalid glTF JSON.') from e

def validate_local_uris(doc, root):
    root=Path(root).resolve()
    for key in ('buffers','images'):
        for item in doc.get(key,[]):
            uri=item.get('uri')
            if uri is None: continue
            if not isinstance(uri,str): raise GltfError('Invalid asset URI.')
            if uri.startswith('data:'): continue
            uri=unquote(uri).replace('\\','/')
            parsed=urlsplit(uri)
            if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment or uri.startswith('/'):
                raise GltfError(f'Only relative local asset files are supported: {uri}')
            if '..' in Path(uri).parts: raise GltfError(f'External resource cannot escape input folder: {uri}')
            target=(root/uri).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                raise GltfError(f'Missing or out-of-folder resource: {uri}')

def check_input(path, for_optimization=False):
    doc=load_document(path)
    if not isinstance(doc,dict) or doc.get('asset',{}).get('version')!='2.0': raise GltfError('Only glTF 2.0 assets are supported.')
    validate_local_uris(doc,path.parent)
    # Never silently reinterpret compressed, instanced, custom-extension assets.
    supported={'KHR_materials_unlit','KHR_texture_transform'}
    unsupported=set(doc.get('extensionsUsed',[]))|set(doc.get('extensionsRequired',[]));unsupported-=supported
    if unsupported: raise GltfError('Unsupported glTF extension(s): '+', '.join(sorted(unsupported)))
    if for_optimization and (doc.get('skins') or doc.get('animations') or any(p.get('targets') for m in doc.get('meshes',[]) for p in m.get('primitives',[]))):
        raise GltfError('Animation, skinning, or morph targets detected; optimization is intentionally disabled for this asset.')
    return doc
