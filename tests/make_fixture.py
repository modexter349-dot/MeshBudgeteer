# Run by Blender. Original UV sphere and procedural painted checker.
import bpy, sys
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=32)
o=bpy.context.object;o.name='Test sphere'
m=bpy.data.materials.new('Procedural paint');m.use_nodes=True;o.data.materials.append(m)
image=bpy.data.images.new('Checker',width=128,height=64,alpha=True)
image.pixels.foreach_set([v for y in range(64) for x in range(128) for v in ((.8,.26,.12,1.) if (x//8+y//8)%2 else (.1,.45,.8,.55))]);image.pack()
n=m.node_tree.nodes.new('ShaderNodeTexImage');n.image=image
p=m.node_tree.nodes.get('Principled BSDF');m.node_tree.links.new(n.outputs['Color'],p.inputs['Base Color']);m.node_tree.links.new(n.outputs['Alpha'],p.inputs['Alpha'])
folder=Path(sys.argv[sys.argv.index('--')+1]);bpy.ops.wm.save_as_mainfile(filepath=str(folder/'sphere.blend'));bpy.ops.export_scene.gltf(filepath=str(folder/'sphere.glb'),export_format='GLB',export_animations=False)

bpy.ops.export_scene.gltf(filepath=str(folder/'sphere.gltf'),export_format='GLTF_SEPARATE',export_animations=False)
