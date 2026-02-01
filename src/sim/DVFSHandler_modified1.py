from m5.params import *
from m5.SimObject import SimObject
from m5.proxy import *

class DVFSHandler(SimObject):
    type = "DVFSHandler"
    cxx_header = "sim/dvfs_handler.hh"
    # cxx_header = "sim/dvfs_handler.cc"

    #define the parameters for the core_ids_to_monitor and performance_levels
    core_ids_to_monitor = VectorParam.UInt32([], "List of core IDs to monitor")    # core_ids_to_monitor = Param.VectorParam.UInt32([], "Core IDs to monitor for DVFS")
    
    #define the parameters for the performance_levels
    performance_levels = VectorParam.String([], "List of performance levels")    # performance_levels = Param.VectorParam.String([], "Performance levels for DVFS")

   
    cxx_class = "gem5::DVFSHandler"

    domains = VectorParam.SrcClockDomain([], "List of controllable clock domains")
    sys_clk_domain = Param.SrcClockDomain(
        Parent.clk_domain, "System clock domain"
    )
    enable = Param.Bool(False, "Enable/Disable the handler")
    transition_latency = Param.Latency(
        "100us", "Fixed latency for performance level migration"
    )

    #define the parameters for the core_ids_to_monitor and performance_levels
    

    def __init__(self, **kwargs):
        super().__init__(**kwargs)


    def setPerformanceLevels(self, performance_levels):
        if hasattr(self, '_cxx_obj'):
            self._cxx_obj.setPerformanceLevels(performance_levels)
        else:
            print("Error: _cxx_obj is not initialized.")  


    def setCoreIdsToMonitor(self, core_ids):  
        if hasattr(self, '_cxx_obj'):
            self._cxx_obj.setCoreIdsToMonitor(core_ids)
        else:
            print("Error: _cxx_obj is not initialized.") 


    def monitorWorkload(self, core_ids, workload):
        if hasattr(self, '_cxx_obj'):
            self._cxx_obj.monitorWorkload(core_ids, workload)
        else:
            print("Error: _cxx_obj is not initialized.")



   










