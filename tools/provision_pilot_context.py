"""One-off scoped association of the two places explicitly shown for SIG JE 405."""
import asyncio,os
async def make_scope(gps):
    markers=await gps.request('USER_GET_MARKERS',300);zones=await gps.request('USER_GET_ZONES',300)
    assert isinstance(markers,dict) and isinstance(zones,dict)
    selected_markers=[str(k) for k,v in markers.items() if v.get('name')=='eh-systemhaus e.K.']
    selected_zones=[str(k) for k,v in zones.items() if v.get('name','').startswith('Test Zone G')]
    assert len(selected_markers)==len(selected_zones)==1,'Expected pilot places were not uniquely identified'
    return {'marker_ids':selected_markers,'zone_ids':selected_zones,'zone_labels':{selected_zones[0]:'Test Zone Göggingen'}}
async def main():
    assert os.getenv('GOLDI_ENV')=='production','Run only in the authorized pilot container'
    from goldi.app import create_app
    from goldi.models import Vehicle,VehiclePresentation,Audit
    from sqlalchemy import select
    app=create_app();scope=await make_scope(app.state.provider)
    with app.state.DB() as db:
        v=db.scalar(select(Vehicle).where(Vehicle.imei=='354017111433286').with_for_update());assert v and v.source in ('hybrid','gps_reference')
        row=db.get(VehiclePresentation,v.id)
        if not row:row=VehiclePresentation(vehicle_id=v.id);db.add(row)
        row.settings={**(row.settings or {}),**scope};db.add(Audit(actor='maintenance',action='vehicle.context.initialize',target=v.id));db.commit()
    print('Pilot context: one explicitly authorized marker and one zone assigned.')
if __name__=='__main__':asyncio.run(main())
