import m5
from m5.objects import *

# Create a system object
system = System()

# Set the clock for the system
system.clk_domain = SrcClockDomain()
system.clk_domain.clock = '3GHz'
system.clk_domain.voltage_domain = VoltageDomain()

# Set the memory mode to atomic
system.mem_mode = 'atomic'

# Create a CPU object
system.cpu = X86TimingSimpleCPU()

# Create an I/O controller
system.iobus = IOXBar()

# Create a memory bus
system.membus = SystemXBar()

# Create a DDR3 memory controller
system.mem_ctrl = MemCtrl()
system.mem_ctrl.dram = DDR3_1600_8x8()
system.mem_ctrl.dram.range = AddrRange('512MB')

# Connect the components
system.cpu.icache_port = system.membus.cpu_side_ports
system.cpu.dcache_port = system.membus.cpu_side_ports
system.cpu.createInterruptController()
system.mem_ctrl.port = system.membus.mem_side_ports

# Set the kernel and disk image
system.workload = X86FsLinux()
system.workload.object_file = 'binaries/x86/linux/vmlinux'
system.workload.readfile = 'disks/x86root.img'

# Create a process for the system
process = Process()
process.executable = 'binaries/x86/linux/hello'
system.workload.object_file.addProcess(process)

# Run the simulation
root = Root(full_system=True, system=system)
m5.instantiate()

print('Running the simulation')
exit_event = m5.simulate()

print('Exiting @ tick %i because %s' % (m5.curTick(), exit_event.getCause()))
