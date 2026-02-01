import m5
from m5.objects import *

# Create a system object and set the memory mode to 'timing' for system call emulation
system = System()
system.mem_mode = 'timing'

# Create a Cortex-A72 CPU cluster with 4 cores
system.cpu_cluster = A72CpuCluster(cpu_count=4)

# Set the memory size to 8GB
system.mem_ranges = AddrRange('8GB')

# Create a DDR4 memory controller and connect it to the system
system.mem_ctrl = MemCtrl()
system.mem_ctrl.dram = DDR4_2400_8x8()
system.mem_ctrl.dram.range = system.mem_ranges[0]

# Create a voltage domain for the CPU cluster
system.voltage_domain = VoltageDomain()
system.voltage_domain.voltage = '1.2V'

# Create a clock domain for the CPU cluster
system.clk_domain = SrcClockDomain()
system.clk_domain.clock = '1.5GHz'
system.clk_domain.voltage_domain = system.voltage_domain

# Assign the clock domain to the CPU cluster
system.cpu_cluster.clk_domain = system.clk_domain

# Set up the system for system call emulation
system.system_port = system.cpu_cluster.clk_domain.clk_src
system.kernel = binary('/home/said/Gem5/ARM/gem5/fs_images/disks/workloads/Arm_workloads/prime_num')
system.workload = SEWorkload.init_compatible(system.kernel.entry)

# Create an instance of the system and start the simulation
root = Root(full_system=False, system=system)
m5.instantiate()

print('Running the simulation')
exit_event = m5.simulate()

print(f'Exiting @ tick {m5.curTick()} because {exit_event.getCause()}')

# Define constants for enabling ARM PMU access
ARMV8_PMUSERENR_EN_EL0 = (1 << 0)  # EL0 access enable
ARMV8_PMUSERENR_CR = (1 << 2)  # Cycle counter read enable
ARMV8_PMUSERENR_ER = (1 << 3)  # Event counter read enable

# Enable user-mode access to counters
# ...