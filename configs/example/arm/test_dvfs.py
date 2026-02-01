import os
import m5
from m5.util import addToPath
from m5.objects import *
from m5.options import *
import argparse
import sys


# Set up the system (example, you need to fill in the details)
system = System()

# Define the clock domain for the system
system.clk_domain = SrcClockDomain()
system.clk_domain.clock = '1GHz'
system.clk_domain.voltage_domain = VoltageDomain()

# Instantiate the DVFSHandler
dvfs_handler = DVFSHandler(
    enable=True,
    transition_latency='200us',
    core_ids_to_monitor=[0, 1],
    performance_levels=[0, 1],
    sys_clk_domain=system.clk_domain
)
print("DVFSHandler instantiated")

# Add the DVFSHandler to the system
system.dvfs_handler = dvfs_handler

# Create the root object
root = Root(full_system=True, system=system)

# Instantiate the simulation
m5.instantiate()

print("Begin simulation")
# Start the simulation (e.g., for a specified time or until a condition)
m5.simulate()

# Check if C++ instance is available using the correct simobj_path
simobj_path = dvfs_handler.path()
if dvfs_handler.get_simobj(simobj_path):
    print("C++ instance of DVFSHandler is available.")
else:
    print("C++ instance of DVFSHandler is not available. Check gem5 build.")
    sys.exit(1)

# List and print all methods and parameters of the DVFSHandler instance
print("DVFSHandler instance methods and parameters:")
for name in dir(dvfs_handler):
    if not name.startswith('__'):
        print(name)
        print(getattr(dvfs_handler, name))

# Example of calling a method if it exists
if hasattr(dvfs_handler, 'monitorWorkload'):
    dvfs_handler.monitorWorkload()
    print("Called monitorWorkload")

# Example of setting performance levels
if hasattr(dvfs_handler, 'setPerformanceLevels'):
    levels = {
        'LOW': ('0.9V', '1GHz'),
        'MEDIUM': ('1.0V', '1.5GHz'),
        'HIGH': ('1.1V', '2.0GHz')
    }
    dvfs_handler.setPerformanceLevels(levels)
    print("Called setPerformanceLevels with levels:", levels)

# Example of adjusting DVFS for a specific core
if hasattr(dvfs_handler, 'adjustDVFS'):
    core_id = 0
    dvfs_handler.adjustDVFS(core_id)
    print(f"Called adjustDVFS for core {core_id}")

# Example of checking the current performance level of a domain
if hasattr(dvfs_handler, 'perfLevel'):
    domain_id = 0
    perf_level = dvfs_handler.perfLevel(domain_id)
    print(f"Current performance level for domain {domain_id}: {perf_level}")

# Example of checking enabled status
if hasattr(dvfs_handler, 'checkEnabled'):
    is_enabled = dvfs_handler.checkEnabled()
    print(f"DVFSHandler enabled status: {is_enabled}")
