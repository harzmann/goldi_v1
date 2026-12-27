"""Independent mesh section audit in supplied print orientation, 0.2 mm layers.
Detects floating islands and local material beyond a 45-degree layer offset.
This is a geometry screen, not a physical print or a slicer/G-code certification.
"""
from pathlib import Path
import json,time,math
import numpy as np
import trimesh
from shapely import unary_union,make_valid
O=Path(__file__).resolve().parents[1]
results={};h=.2
for f in sorted((O/'stl').glob('*.stl')):
 mesh=trimesh.load(f,force='mesh');zs=np.arange(.1,float(mesh.bounds[1,2]),h)
 paths=mesh.section_multiplane([0,0,0],[0,0,1],zs)
 prev=None;islands=[];overhangs=[]
 for z,path in zip(zs,paths):
  if path is None:continue
  cur=make_valid(unary_union(path.polygons_full))
  if prev is not None:
   comps=list(cur.geoms) if hasattr(cur,'geoms') else [cur]
   for p in comps:
    if p.area>.06 and p.intersection(prev.buffer(.02)).area<.001:islands.append({'z_mm':round(float(z),2),'area_mm2':round(p.area,3)})
   extra=make_valid(cur.difference(prev.buffer(.21,join_style='round')))
   regions=list(extra.geoms) if hasattr(extra,'geoms') else [extra]
   for p in regions:
    if p.area<.035:continue
    b=p.bounds
    # Small bridge or mesh/contour residue: report explicitly rather than hiding it.
    rect=p.minimum_rotated_rectangle
    coords=list(rect.exterior.coords) if rect.geom_type=='Polygon' else []
    widths=[math.dist(coords[i],coords[i+1]) for i in range(len(coords)-1)]
    overhangs.append({'z_mm':round(float(z),2),'area_mm2':round(p.area,3),'short_extent_mm':round(min(widths),3) if widths else 0,'bbox_mm':[round(float(x),2) for x in b]})
  prev=cur
 results[f.stem]={'layers':len(zs),'floating_islands':islands,'beyond_45deg_regions':overhangs,'max_extra_area_mm2':max([x['area_mm2'] for x in overhangs],default=0)}
 print(f.stem,'islands',len(islands),'overhang regions',len(overhangs),'max area',results[f.stem]['max_extra_area_mm2'],flush=True)
out={'layer_mm':h,'allowed_lateral_growth_mm':.21,'numeric_area_filter_mm2':.035,'physical_print_performed':False,'parts':results}
(O/'print_layer_audit.json').write_text(json.dumps(out,indent=2))
