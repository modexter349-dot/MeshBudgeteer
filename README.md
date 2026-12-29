# MeshBudgeteer

**Local game asset optimizer** — analyze a 3D asset and create a smaller, separately saved GLB with real Blender mesh decimation and texture resampling. Designed for indie developers preparing **static environment props** for games, not for animated characters.

## Quick start

1. Install Python 3.10+ and [Blender](https://www.blender.org/) 4.3+. Blender must be on PATH, or supply `--blender` with its executable path. The current version was tested with Blender 4.3.2 and Python 3.12.
2. Extract this project. In a terminal, `cd` into the project directory. No dependency download or account is required to run from source.

```text
python -m meshbudgeteer inspect path/to/prop.glb
python -m meshbudgeteer optimize path/to/prop.glb path/to/prop-low.glb --mesh-ratio 0.6 --texture-size 1024
python -m meshbudgeteer gui
```

Windows example when Blender is not on PATH:

```powershell
py -m meshbudgeteer optimize .\prop.blend .\prop-low.glb --mesh-ratio 0.5 --texture-size 512 --blender "C:\Program Files\Blender Foundation\Blender 4.3\blender.exe"
```

Set `MESHBUDGETEER_BLENDER` once to avoid passing the executable every run. The GUI supports browsing for Blender too. Tkinter is included in typical Windows Python installers; Linux distributions may need a separate `python3-tk` system package. The CLI works without Tkinter. For an installed command, optionally use `python -m pip install . --no-build-isolation` if your environment already has setuptools and wheel installed. Direct module execution above is the offline default. Blender is a separate application and is not included in this repository.

## Workflow

- **Analyze:** local GLB, glTF 2.0 and Blender files. Reports actual imported topology, mesh objects, per-mesh triangles and vertices, material slots, node-linked texture dimensions and asset file size. Counts per mesh object, so repeated geometry is counted once per object, not as unique geometry. For `.gltf`, external resources are separate files: see the combined source size.
- **Optimize:** choose a retained mesh fraction (0.05–1.00, where 0.6 targets about 60% of triangles) and an image long-edge cap in pixels. Original meshes with fewer than 12 triangles are left alone. Blender's native static collapse decimator and image resizing operate in memory. Image dimensions retain aspect ratio to the nearest pixel; smaller images are never enlarged. The output is **a different, new GLB**.
- **Validate:** the exported GLB is imported again into Blender before delivery. The report shows observed triangle/vertex counts, texture dimensions, file bytes, settings and a warning that file size may increase. Export is discarded if it contains no triangles or exceeds the requested texture limit. The source remains untouched, and an existing destination is refused rather than overwritten.
- **Review:** open the new GLB in Blender or your engine, review silhouette, shading, UV seams, transparency and collision proxies, and adjust ratio or size as needed. This is not a lossy operation you should blindly apply to a final hero asset.

```text
python -m meshbudgeteer inspect ./crate.gltf --json
python -m meshbudgeteer optimize ./crate.glb ./crate-mobile.glb --mesh-ratio .35 --texture-size 512 --report ./crate-report.json
```

A machine-readable output is available via `--json`. `--report` requires a new file, avoiding report overwrites. CLI errors return exit code 2.

## Scope and limitations

- Optimization is deliberately **static only**. Animation, rigging, morph targets/shape keys, constraints, instancing, linked Blender libraries, existing Blender modifiers, unsupported scene geometry, missing texture data, and floating-point textures block optimization. Apply modifiers intentionally to another source copy if needed. No animated or skinned model is silently simplified. Inspection can return blockers instead of an optimization candidate.
- GLB/glTF input must use basic glTF 2.0. Remote URIs, out-of-directory traversal, missing external resources and unrecognized extensions are rejected; only `KHR_materials_unlit` and `KHR_texture_transform` are currently accepted. Draco, meshopt and KTX2 inputs are not supported. Output is ordinary Blender-generated GLB, not a byte-for-byte glTF patch. Custom extension metadata and complex Blender shader graphs cannot be guaranteed to round-trip, and glTF export can bake/split vertices and change texture encoding. Cameras and lights are omitted. Only the active Blender scene is inspected/exported. Test material/UV fidelity in your game engine; no claim that arbitrary complex PBR shader graphs round-trip perfectly.
- This is a local tool, not a sandbox for downloaded or malicious Blender files. Only open `.blend` files you trust. Blender starts with automatic scripts disabled, but Blender itself parses local 3D assets and may use linked local dependencies. Keep Blender updated. No network service, telemetry, account or runtime remote dependency is used by MeshBudgeteer.
- Only Python's standard library is needed by MeshBudgeteer. Blender 4.3.2 has been tested. The desktop GUI is an optional convenience; the headless CLI and Blender worker are the tested workflow. No FPS or runtime memory guarantee is implied by smaller geometry.
- The GUI runs jobs in a background thread. Let Blender finish the current job before closing it. Output in progress is isolated in a temporary directory, and the final filename is not created until validation succeeds.

## Tests

```text
python -m unittest discover -s tests -v
```

Unit tests cover existing destination protection, malformed GLB, path traversal/remote URIs and static-only skin rejection, and the integration tests generate an original UV sphere with a transparent procedural checker texture in Blender. Actual Blender optimization verifies a real triangle count decrease, an aspect-preserving 128×64 to 64×32 texture resize, source SHA-256 preservation, a reimported GLB with nonzero triangles, and overwrite refusal. No private game asset or proprietary artwork is included.

See `examples/verified-report.json` for an actual example run. Demo inputs and outputs are generated by included original fixture code.

## License

MIT. MeshBudgeteer is an independent project. Blender and other tools retain their own licenses. There is no affiliation with Kenney Asset Forge or other asset optimizer projects.
