import m5
from m5.objects import *

system = System()

# Define the clock domain
system.clk_domain = SrcClockDomain()
system.clk_domain.clock = "1GHz"

# Create a Voltage Domain object
voltage_domain = VoltageDomain()
voltage_domain.voltage = "1.2V"

# Assign the voltage domain to the clock domain
system.clk_domain.voltage_domain = voltage_domain

# Set up memory
system.mem_mode = "atomic"
system.mem_ranges = [AddrRange("512MB")]

# CPU Configuration
system.cpu = AtomicSimpleCPU()

# Memory Controller
system.membus = SystemXBar()
system.cpu.icache_port = system.membus.cpu_side_ports
system.cpu.dcache_port = system.membus.cpu_side_ports

# Raspberry Pi 3 uses ARM Cortex-A53 cores
system.cpu.createInterruptController()

# Memory configuration (LPDDR2)
system.mem_ctrl = MemCtrl()
system.mem_ctrl.dram = DDR3_1600_8x8()
system.mem_ctrl.dram.range = system.mem_ranges[0]
system.mem_ctrl.port = system.membus.mem_side_ports

# Path to the binary executable of the workload
binary_path ="/home/said/Gem5/ARM/gem5/fs_images/disks/workloads/Arm_workloads/prime_num"

# Workload
system.workload = SEWorkload.init_compatible(binary_path)

# System Port
system.system_port = system.membus.cpu_side_ports

# Create a process
process = Process()
process.cmd = [binary_path]

# Connect the process to the CPU
system.cpu.workload = process
system.cpu.createThreads()

# Instantiate the system
root = Root(full_system=False, system=system)
m5.instantiate()

# Simulation start
print("Beginning simulation!")
exit_event = m5.simulate()
print("Exiting @ tick %i because %s" % (m5.curTick(), exit_event.getCause()))
