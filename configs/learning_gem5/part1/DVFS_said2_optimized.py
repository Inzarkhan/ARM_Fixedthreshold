import m5
from m5.objects import *
import os

# Create the system
system = System()

# Setup the clock and voltage domains
system.clk_domain = SrcClockDomain()
system.clk_domain.clock = "1.7GHz"

# Create a Voltage Domain object
voltage_domain = VoltageDomain()
voltage_domain.voltage = "1.0V"  # Set the voltage value (in Volts)

# Assign the voltage domain to the clock domain
system.clk_domain.voltage_domain = voltage_domain

system.mem_mode = "atomic"
system.mem_ranges = [AddrRange("512MB")]

# Create multiple CPUs
num_cores = 5  # Change this to the number of cores you want
system.cpu = [ArmAtomicSimpleCPU() for _ in range(num_cores)]

system.membus = SystemXBar()

# Connect each CPU to the membus
for cpu in system.cpu:
    cpu.icache_port = system.membus.cpu_side_ports
    cpu.dcache_port = system.membus.cpu_side_ports
    cpu.createInterruptController()

system.mem_ctrl = MemCtrl()
system.mem_ctrl.dram = DDR3_1600_8x8()
system.mem_ctrl.dram.range = system.mem_ranges[0]
system.mem_ctrl.port = system.membus.mem_side_ports
system.system_port = system.membus.cpu_side_ports

# Define the workload
binary = "/home/said/Gem5/ARM/gem5/fs_images/disks/workloads/Arm_workloads/Mandelbrot_cpuintensive"

if not os.path.isfile(binary):
    raise FileNotFoundError(f"Binary not found: {binary}")

# Initialize system workload for SE mode
system.workload = SEWorkload.init_compatible(binary)

# Assign the workload to each CPU
process = Process()
process.cmd = [binary]

for cpu in system.cpu:
    cpu.workload = process
    cpu.createThreads()

# Define multiple performance levels for DVFS
performance_levels = [("1.2GHz", "0.9V"), ("1.7GHz", "1.0V"), ("2.2GHz", "1.1V")]

# Create a clock domain for DVFSHandler to manage (excluding the system clock domain)
dvfs_clk_domain = SrcClockDomain()
dvfs_clk_domain.clock = "1.2GHz"  # Set an initial clock frequency
dvfs_clk_domain.voltage_domain = voltage_domain

# Ensure the clock domain has a properly assigned ID
dvfs_clk_domain.domain_id = 1  # Assign a unique domain ID

# Create DVFSHandler
dvfs_handler = DVFSHandler(
    sys_clk_domain=system.clk_domain,
    enable=True,
    transition_latency="50us",  # Reduced transition latency for quicker adjustments
    domains=[dvfs_clk_domain],  # Only include the new DVFS clock domain
)

# Check if DVFSHandler has the setPerformanceLevels method (commented out if not available)
if hasattr(dvfs_handler, "setPerformanceLevels"):
    # Set the performance levels
    dvfs_handler.setPerformanceLevels(
        {
            "LOW": ("1.2GHz", "0.9V"),
            "MEDIUM": ("1.7GHz", "1.0V"),
            "HIGH": ("2.2GHz", "1.1V"),
        }
    )
else:
    print("DVFSHandler doesn't have a setPerformanceLevels method.")

# Add DVFSHandler to the system
system.dvfs_handler = dvfs_handler

# Set up periodic event for theas algorithm
def theas_algorithm_periodic_event(dvfs_handler, period):
    dvfs_handler.monitorWorkload()
    dvfs_handler.adjustDVFS()
    m5.periodic_event(theas_algorithm_periodic_event, period)

# Set up an event to schedule the theas algorithm after the simulation starts
class ScheduletheasAlgorithmEvent(m5.Event):
    def __init__(self, dvfs_handler, period):
        super(ScheduletheasAlgorithmEvent, self).__init__(priority=0)
        self.dvfs_handler = dvfs_handler
        self.period = period

    def __call__(self):
        theas_algorithm_periodic_event(self.dvfs_handler, self.period)

# Set up the root and instantiate the simulation
root = Root(full_system=False, system=system)
m5.instantiate()

# Schedule the event to schedule the theas algorithm
ScheduletheasAlgorithmEvent(
    dvfs_handler, "500us"
)  # Reduced period for more frequent adjustments

print("Beginning simulation!")
exit_event = m5.simulate()
print("Exiting @ tick %i because %s" % (m5.curTick(), exit_event.getCause()))
