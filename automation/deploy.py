import os
from nornir import InitNornir
from nornir.core.plugins.inventory import InventoryPluginRegister
from nornir_infrahub.plugins.inventory.infrahub import InfrahubInventory
from nornir_infrahub.plugins.tasks import get_artifact
from nornir_napalm.plugins.tasks import napalm_configure
from nornir_rich.functions import print_result
from nornir_rich.progress_bar import RichProgressBar


InventoryPluginRegister.register("InfrahubInventory", InfrahubInventory)

nr = InitNornir(
    inventory = {
        "plugin": "InfrahubInventory",
        "options": {
            "address": os.environ["INFRAHUB_ADDRESS"],
            "token": os.environ["INFRAHUB_API_TOKEN"],
            "host_node": {"kind": "DcimDevice"},
            "group_mappings": ["Backbone_Devices",]            
        },
    }
)

for host in nr.inventory.hosts.values():
    host.platform = "eos"
    host.username = os.environ.get("EOS_USERNAME", "admin")
    host.password = os.environ.get("EOS_PASSWORD", "admin")
    host.hostname = host.name 
    
def deploy_infrahub_artifact(task):
    arttifact = task.run(task=get_artifact, artifact="config")
    task.run(task=napalm_configure, configuration=arttifact[0].result,replace=False)

backbone = nr.filter(filter_func=lambda h: "Backbone_Devices" in h.groups)
nr_with_process = backbone.with_processors([RichProgressBar()])
results = nr_with_process.run(task=deploy_infrahub_artifact)
print_result(results)