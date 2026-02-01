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

# Create a memory bus
system.membus = SystemXBar()

# Create CPUs
num_cores = 1  # Use 1 core for simplicity
system.cpu = [AtomicSimpleCPU() for _ in range(num_cores)]

# Connect each CPU to the memory bus
for cpu in system.cpu:
    cpu.createInterruptController()
    cpu.icache_port = system.membus.cpu_side_ports
    cpu.dcache_port = system.membus.cpu_side_ports

# Setup memory
system.mem_ctrl = MemCtrl()
system.mem_ctrl.dram = DDR3_1600_8x8()
system.mem_ctrl.dram.range = system.mem_ranges[0]
system.mem_ctrl.port = system.membus.mem_side_ports
system.system_port = system.membus.cpu_side_ports

# Define the workload
binary = "/home/said/Gem5/ARM/gem5/fs_images/disks/workloads/Arm_workloads/Mandelbrot_mix"

system.workload = SEWorkload.init_compatible(binary)

process = Process()
process.cmd = [binary]
system.cpu[0].workload = process
system.cpu[0].createThreads()

# Setup DVFSHandler and other configurations (if needed)

# Set up the root and instantiate the simulation
root = Root(full_system=False, system=system)
m5.instantiate()

# Start simulation
print("Beginning simulation!")
exit_event = m5.simulate()
print("Exiting @ tick %i because %s" % (m5.curTick(), exit_event.getCause()))
