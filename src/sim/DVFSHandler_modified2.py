from m5.params import *
from m5.proxy import *
from m5.SimObject import SimObject


class DVFSHandler(SimObject):
    type = 'DVFSHandler'
    cxx_header = "sim/dvfs_handler.hh"
    cxx_class = 'gem5::DVFSHandler'

    # System domain (its clock and voltage) is not controllable
    sys_clk_domain = Param.SrcClockDomain(
        Parent.clk_domain, "Clk domain in which the handler is instantiated"
    )
    enable = Param.Bool(False, "Enable/Disable the handler")
    performance_levels = VectorParam.String([], "List of performance levels")
    core_ids_to_monitor = VectorParam.UInt32([], "List of core IDs to monitor")
    transition_latency = Param.Latency("100us", "Fixed latency for performance level migration")
    domains = VectorParam.SrcClockDomain([], "List of clock domains managed by the DVFS handler")



    def setPerformanceLevels(self, levels):
        if not self._ccObject:
            print("Warning: C++ object not initialized. Setting Python attribute.")
            self.performance_levels = levels
        else:
            self._ccObject.setPerformanceLevels(levels)

    def setCoreIdsToMonitor(self, core_ids):
        if not self._ccObject:
            print("Warning: C++ object not initialized. Setting Python attribute.")
            self.core_ids_to_monitor = core_ids
        else:
            self._ccObject.setCoreIdsToMonitor(core_ids)

    def monitorWorkload(self, core_id, workload):
        if not self._ccObject:
            print("Error: C++ object not initialized. Cannot monitor workload.")
        else:
            self._ccObject.monitorWorkload(core_id, workload)