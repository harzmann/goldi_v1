param([string]$Container = 'dtco-esp32-carrier-20261217a', [string]$Root = '/work/goldi_c8')
$ErrorActionPreference = 'Stop'
function Kicad([string[]]$KArgs) {
    & docker exec $Container kicad-cli @KArgs
    if ($LASTEXITCODE -ne 0) { throw "KiCad export/check failed: $KArgs" }
}
$PCB = "$Root/cad/esp32_akku_c8.kicad_pcb"
$SCH = "$Root/cad/esp32_akku_c8.kicad_sch"
Kicad -KArgs @('sch','erc','--exit-code-violations','--format','json','-o',"$Root/release/erc.json",$SCH)
Kicad -KArgs @('pcb','drc','--exit-code-violations','--schematic-parity','--format','json','-o',"$Root/release/drc.json",$PCB)
Kicad -KArgs @('sch','export','pdf','-o',"$Root/release/stromlaufplan_A3.pdf",$SCH)
Kicad -KArgs @('sch','export','netlist','--format','kicadxml','-o',"$Root/release/schematic.net.xml",$SCH)
Kicad -KArgs @('pcb','export','gerbers','-o',"$Root/release/gerbers/",'--layers','F.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts','--use-drill-file-origin',$PCB)
Kicad -KArgs @('pcb','export','drill','-o',"$Root/release/gerbers/",'--drill-origin','plot','--excellon-separate-th','--excellon-oval-format','route','--generate-map','--map-format','pdf',$PCB)
Kicad -KArgs @('pcb','export','ipcd356','-o',"$Root/release/esp32_akku_c8.ipc",$PCB)
Kicad -KArgs @('pcb','export','pdf','--mode-separate','--black-and-white','--sketch-pads-on-fab-layers','-o',"$Root/release/pcb_layers.pdf/",'--common-layers','Edge.Cuts','--layers','F.Cu,B.Cu,F.Fab,F.Silkscreen,Edge.Cuts',$PCB)
