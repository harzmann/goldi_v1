"""Read-only deployment projection plus an in-memory raster conversion smoke check."""
import asyncio,base64,io,json
from PIL import Image
from sqlalchemy import select
from goldi.app import create_app
from goldi.models import Vehicle,VehiclePresentation
from goldi.companion import summary
from goldi.vehicle_images import prepare_photo
from goldi.sensor_management import presets
async def main():
    app=create_app()
    with app.state.DB() as db:
        vehicle=db.scalar(select(Vehicle).where(Vehicle.imei=='354017111433286'));assert vehicle
        presentation=db.get(VehiclePresentation,vehicle.id);assert presentation and len(presentation.settings['marker_ids'])==1 and len(presentation.settings['zone_ids'])==1
        data=await app.state.provider.latest(vehicle.imei,vehicle.mapping);status=await summary(app.state.provider,data,presentation.settings)
    assert status['plate'] and status['odometer_km'] is not None and status['address']
    assert status['nearest_marker'] and status['nearest_zone']
    image=io.BytesIO();Image.new('RGB',(16,10),'blue').save(image,format='PNG');jpeg=prepare_photo(base64.b64encode(image.getvalue()).decode());assert jpeg.startswith(b'\xff\xd8')
    print(json.dumps({'plate':status['plate'],'odometer_km':status['odometer_km'],'address_available':bool(status['address']),'nearest_marker':status['nearest_marker'],'nearest_zone':status['nearest_zone'],'sensor_presets':len(presets()),'linux_photo_conversion':True,'production_photo_not_modified':True}))
asyncio.run(main())
