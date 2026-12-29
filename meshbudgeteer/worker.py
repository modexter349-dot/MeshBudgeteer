"""Executed exclusively by locally installed Blender, not regular Python."""
import json, sys, os, traceback
from pathlib import Path
import bpy


def load_asset(path):
    path = Path(path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.suffix.lower() == '.blend':
        bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    else:
        bpy.ops.import_scene.gltf(filepath=str(path))


def scene_images():
    # Only node-linked images from materials attached to the current scene's mesh objects.
    materials = {m for obj in bpy.context.scene.objects if obj.type=='MESH' for m in obj.data.materials if m}
    found = set(); visited = set()
    def visit(tree):
        if not tree or tree in visited: return
        visited.add(tree)
        for node in tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image: found.add(node.image)
            elif node.type == 'GROUP': visit(node.node_tree)
    for mat in materials:
        if mat.use_nodes: visit(mat.node_tree)
    return sorted(found,key=lambda i:i.name)


def analyze(path):
    meshes=[]; restrictions=[]
    if bpy.data.libraries: restrictions.append('Linked external Blender libraries are not supported')
    objects=list(bpy.context.scene.objects)
    for obj in objects:
        if obj.animation_data and (obj.animation_data.action or obj.animation_data.nla_tracks or obj.animation_data.drivers):
            restrictions.append(f'{obj.name}: animated/driven object')
        if obj.constraints:
            restrictions.append(f'{obj.name}: constrained object')
        if obj.type == 'ARMATURE': restrictions.append(f'{obj.name}: armature/skinned asset')
        elif obj.type == 'MESH':
            mesh=obj.data
            mesh.calc_loop_triangles()
            meshes.append({'name':obj.name,'vertices':len(mesh.vertices),'triangles':len(mesh.loop_triangles),'materials':len([m for m in mesh.materials if m])})
            if mesh.shape_keys: restrictions.append(f'{obj.name}: shape keys/morph targets')
            if obj.modifiers: restrictions.append(f'{obj.name}: existing modifiers (apply intentionally before optimization)')
            if mesh.animation_data: restrictions.append(f'{obj.name}: animated mesh')
            for mat in mesh.materials:
                if mat and (mat.animation_data or (mat.node_tree and mat.node_tree.animation_data)):
                    restrictions.append(f'{mat.name}: animated material')
        elif obj.type not in {'EMPTY','LIGHT','CAMERA'}:
            restrictions.append(f'{obj.name}: unsupported object type {obj.type}')
        if obj.instance_type!='NONE': restrictions.append(f'{obj.name}: instanced scene geometry')
    textures=[]
    for img in scene_images():
        w,h = img.size[:]
        textures.append({'name':img.name,'width':int(w),'height':int(h),'source':img.source,'pixels':int(w)*int(h)})
        if not w or not h: restrictions.append(f'{img.name}: missing image data')
        if img.source not in {'FILE','GENERATED'}: restrictions.append(f'{img.name}: unsupported image source {img.source}')
        if img.is_float: restrictions.append(f'{img.name}: floating-point texture (HDR texture not supported)')
    if not meshes: restrictions.append('No mesh objects in the active scene')
    return {'file_size_bytes':Path(path).stat().st_size,'mesh_objects':len(meshes),'triangles':sum(m['triangles'] for m in meshes),'vertices':sum(m['vertices'] for m in meshes),'mesh_details':meshes,'textures':textures,'texture_count':len(textures),'texture_pixels':sum(t['pixels'] for t in textures),'optimization_blockers':sorted(set(restrictions))}


def simplify(ratio):
    if ratio>=1: return 0
    applied=0
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH': continue
        obj.data.calc_loop_triangles()
        if len(obj.data.loop_triangles)<12: continue
        if obj.data.users>1: obj.data=obj.data.copy()
        bpy.context.view_layer.objects.active=obj
        m=obj.modifiers.new('MeshBudgeteer static decimation','DECIMATE')
        m.decimate_type='COLLAPSE';m.ratio=ratio;m.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=m.name)
        applied+=1
    return applied


def resize_images(maxdim):
    resized=[]
    for img in scene_images():
        w,h=img.size[:];factor=min(1,maxdim/max(w,h))
        if factor==1: continue
        nw,nh=max(1,round(w*factor)),max(1,round(h*factor))
        # Blender's actual pixel resize and re-pack, not just metadata change.
        img.scale(nw,nh)
        img.pack()
        resized.append({'name':img.name,'from':[w,h],'to':[nw,nh]})
    return resized


def main(j):
    path=Path(j['source'])
    load_asset(path)
    before=analyze(path)
    before['source']=str(path)
    if j['operation']=='inspect': return before
    if before['optimization_blockers']:
        return {'error':'Optimization canceled to preserve unsupported asset:\n- '+'\n- '.join(before['optimization_blockers'])}
    n=simplify(j['mesh_ratio'])
    resized=resize_images(j['texture_size'])
    dest=Path(j['destination'])
    bpy.ops.export_scene.gltf(filepath=str(dest),export_format='GLB',export_apply=False,export_animations=False,export_skins=False,export_cameras=False,export_lights=False,export_yup=True,export_image_format='AUTO')
    if not dest.is_file(): return {'error':'Blender export did not create an output.'}
    load_asset(dest)
    after=analyze(dest)
    if after['mesh_objects']==0 or after['triangles']==0: return {'error':'Export validation did not find any triangles. Output discarded.'}
    if any(max(t['width'],t['height'])>j['texture_size'] for t in after['textures']):
        return {'error':'Export verification found an image above the requested maximum size. Output discarded.'}
    return {'before':before,'after':after,'settings':{'mesh_ratio':j['mesh_ratio'],'texture_size':j['texture_size']},'mesh_objects_decimated':n,'textures_resized':resized,'blender_version':bpy.app.version_string,'notes':['Triangle and vertex counts are measured after reimport; UV seams may split vertices. The requested triangle ratio is approximate.','File size may increase due to format conversion or re-encoding. Check visual quality before shipping.','Static mesh assets only. The original source is not saved or modified.']}

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    try:
        result=main(json.loads(Path(args[0]).read_text(encoding='utf-8')))
    except Exception as e:
        result={'error':f'{type(e).__name__}: {e}'}
        traceback.print_exc()
    Path(args[1]).write_text(json.dumps(result,indent=2),encoding='utf-8')
