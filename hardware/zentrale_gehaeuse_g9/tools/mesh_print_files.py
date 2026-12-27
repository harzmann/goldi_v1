"""Conforming, bounded-edge meshes from native STEP; same geometry as supplier CAD."""
from pathlib import Path
import json,gmsh,trimesh,numpy as np
O=Path(__file__).resolve().parents[1];r={}
for name in ['G9_Unterschale','G9_Oberteil_einteilig']:
 gmsh.initialize();gmsh.option.setNumber('General.Terminal',0)
 gmsh.model.occ.importShapes(str((O/'cad'/(name+'.step')).resolve()));gmsh.model.occ.synchronize()
 for key,value in [('Mesh.MeshSizeMax',2.5),('Mesh.MeshSizeMin',.25),('Mesh.MeshSizeFromCurvature',20),('Mesh.Algorithm',6),('Mesh.Binary',1)]:gmsh.option.setNumber(key,value)
 gmsh.model.mesh.generate(2);tmp=O/'output'/(name+'_gmsh.stl');gmsh.write(str(tmp.resolve()));gmsh.finalize()
 mesh=trimesh.load(tmp,force='mesh');mesh.merge_vertices();mesh.fix_normals();assert mesh.is_watertight and mesh.is_winding_consistent,name
 if 'Oberteil' in name:mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi,[1,0,0]))
 mesh.apply_translation(-mesh.bounds[0]);mesh.export(O/'stl'/(name+'.stl'))
 v=json.loads((O/'validation.json').read_text())['printed_parts'][name]['volume_mm3'];assert abs(mesh.volume-v)/v<.005,(mesh.volume,v)
 r[name]={'mesher':'Gmsh '+gmsh.__version__,'max_edge_target_mm':2.5,'faces':len(mesh.faces),'watertight':bool(mesh.is_watertight),'winding_consistent':bool(mesh.is_winding_consistent),'mesh_volume_mm3':round(mesh.volume,3),'CAD_volume_mm3':v,'relative_volume_error':abs(mesh.volume-v)/v,'bounding_box_mm':[round(float(x),3) for x in mesh.extents]}
(O/'mesh_validation.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
