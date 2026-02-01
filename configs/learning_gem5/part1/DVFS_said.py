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
system.cpu = ArmAtomicSimpleCPU()

system.membus = SystemXBar()

system.cpu.icache_port = system.membus.cpu_side_ports
system.cpu.dcache_port = system.membus.cpu_side_ports

system.cpu.createInterruptController()

system.mem_ctrl = MemCtrl()
system.mem_ctrl.dram = DDR3_1600_8x8()
system.mem_ctrl.dram.range = system.mem_ranges[0]
system.mem_ctrl.port = system.membus.mem_side_ports

system.system_port = system.membus.cpu_side_ports

# Define the workload
thispath = os.path.dirname(os.path.realpath(__file__))
binary = os.path.join(
    thispath,
    "/home/said/Gem5/ARM/gem5/fs_images/disks/workloads/mem_intensive"
)

system.workload = SEWorkload.init_compatible(binary)

process = Process()
process.cmd = [binary]
system.cpu.workload = process
system.cpu.createThreads()

# Define multiple performance levels for DVFS (if the implementation supports it)
performance_levels = [
    ('1.0GHz', '0.9V'),
    ('1.5GHz', '1.0V'),
    ('2.0GHz', '1.1V')
]

# Create a clock domain for DVFSHandler to manage (excluding the system clock domain)
dvfs_clk_domain = SrcClockDomain()
dvfs_clk_domain.clock = "1.0GHz"  # Set an initial clock frequency
dvfs_clk_domain.voltage_domain = voltage_domain

# Ensure the clock domain has a properly assigned ID
dvfs_clk_domain.domain_id = 1  # Assign a unique domain ID

# Create DVFSHandler
dvfs_handler_said = DVFSHandler(
    sys_clk_domain=system.clk_domain,
    enable=True,
    transition_latency='100us',
    domains=[dvfs_clk_domain]  # Only include the new DVFS clock domain
)

# Add DVFSHandler to the system
system.dvfs_handler_said = dvfs_handler_said

# Set up the root and instantiate the simulation
root = Root(full_system=False, system=system)
m5.instantiate()

print("Beginning simulation!")
exit_event = m5.simulate()
print("Exiting @ tick %i because %s" % (m5.curTick(), exit_event.getCause()))
