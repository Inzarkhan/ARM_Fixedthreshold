import os
import m5
from m5.util import addToPath
from m5.objects import *
from m5.options import *
import argparse
import sys

print(sys.path)
m5.util.addToPath("../..")
from common import SysPaths
from common import ObjectList
from common import MemConfig
from common.cores.arm import O3_ARM_v7a, HPI
import devices1

# Default values for kernel, disk image, and root device
default_kernel = "vmlinux.arm64"
default_disk = "linaro-minimal-aarch64.img"
default_root_device = "/dev/vda1"


cpu_types = {
    "atomic": (AtomicSimpleCPU, None, None, None),
    "minor": (MinorCPU, devices1.L1I, devices1.L1D, devices1.L2),
    "hpi": (HPI.HPI, HPI.HPI_ICache, HPI.HPI_DCache, HPI.HPI_L2),
    "o3": (
        O3_ARM_v7a.O3_ARM_v7a_3,
        O3_ARM_v7a.O3_ARM_v7a_ICache,
        O3_ARM_v7a.O3_ARM_v7a_DCache,
        O3_ARM_v7a.O3_ARM_v7aL2,
    ),
}

performance_levels = {
    "high": {"frequency": "1.8GHz", "voltage": "1.2V"},
    "medium": {"frequency": "1.2GHz", "voltage": "1.0V"},
    "low": {"frequency": "0.8GHz", "voltage": "0.8V"},
}

print("Performance levels:", performance_levels)

def create_cow_image(name):
    image = CowDiskImage()
    image.child.image_file = SysPaths.disk(name)
    return image

class CpuPowerOn(MathExprPowerModel):
    def __init__(self, cpu_path,  **kwargs):
        super(CpuPowerOn, self).__init__(**kwargs)
        self.dyn = "voltage * (2 * {}.ipc + 3 * 0.000000001 * {}.dcache.overallMisses / simSeconds)".format(cpu_path, cpu_path)
        self.st = "4 * temp"

class CpuPowerOff(MathExprPowerModel):
    dyn = "0"
    st = "0"

class CpuPowerModel(PowerModel):
    def __init__(self,cpu_path, **kwargs):
        super(CpuPowerModel, self).__init__(**kwargs)
        self.pm = [
            CpuPowerOn(cpu_path),  # ON
            CpuPowerOff(),  # CLK_GATED
            CpuPowerOff(),  # SRAM_RETENTION
            CpuPowerOff(),  # OFF
        ]
        
#L2 Power Model
        
class L2PowerOn(MathExprPowerModel):
    def __init__(self, l2_path, **kwargs):
        super(L2PowerOn, self).__init__(**kwargs)
        print(f"Initializing L2PowerOn with l2_path: {l2_path}")
        if not l2_path or not hasattr(l2_path, 'overallHits') or not hasattr(l2_path, 'overallMisses'):
            print(f"Warning: Invalid l2_path: {l2_path}")
            self.dyn = "0"
            self.st = "0"
        else:
            self.dyn = f"voltage * (2 * {l2_path}.overallHits + 3 * {l2_path}.overallMisses)"
            self.st = "3 * temp"
        
        # Debug prints to check expressions
        print(f"L2PowerOn dyn expression: {self.dyn}")
        print(f"L2PowerOn st expression: {self.st}")

class L2PowerOff(MathExprPowerModel):
    dyn = "0"
    st = "0"
    
      

class L2PowerModel(PowerModel):
    def __init__(self, l2_path, **kwargs):
        super(L2PowerModel, self).__init__(**kwargs)
        # Choose a power model for every power state
        self.pm = [
            L2PowerOn(l2_path),  # ON
            L2PowerOff(),  # CLK_GATED
            L2PowerOff(),  # SRAM_RETENTION
            L2PowerOff(),  # OFF
        ]
        

def create(args):
    print("Creating system...")
    if args.script and not os.path.isfile(args.script):
        print(f"Error: Bootscript {args.script} does not exist")
        sys.exit(1)

    cpu_class = cpu_types[args.cpu][0]
    print(f"Using CPU: {cpu_class}")
    mem_mode = cpu_class.memory_mode()
    want_caches = True if mem_mode == "timing" else False

    print("Initializing SimpleSystem...")
    system = devices1.SimpleSystem(
        want_caches,
        args.mem_size,
        mem_mode=mem_mode,
        workload=ArmFsLinux(object_file=SysPaths.binary(args.kernel)),
        readfile=args.script,
    )

    MemConfig.config_mem(args, system)
    print("Configuring PCI devices1...")
    system.pci_devices1 = [
        PciVirtIO(vio=VirtIOBlock(image=create_cow_image(args.disk_image)))
    ]

    for dev in system.pci_devices1:
        system.attach_pci(dev)

    system.connect()

    # Get the performance level configuration
    performance_level = performance_levels[args.performance_level]
    print(f"Performance level: {performance_level}")

    # Create and configure CPU cluster
    system.cpu_cluster = devices1.ArmCpuCluster(
        system,
        args.num_cores,
        performance_level["frequency"],
        performance_level["voltage"],
        *cpu_types[args.cpu],
        tarmac_gen=args.tarmac_gen,
        tarmac_dest=args.tarmac_dest,
    )
    print("CPU cluster created.")
    
    # Only add L1 caches if they are wanted and not already added
    if want_caches:
        for cpu in system.cpu_cluster.cpus:
            if not hasattr(cpu, 'icache') or not hasattr(cpu, 'dcache'):
                print(f"Adding L1 caches to CPU {cpu}")
                system.cpu_cluster.addL1()
                break
        else:
            print("L1 caches already exist for all CPUs")

    # Integrate CPU power model
    for cpu in system.cpu_cluster.cpus:
        cpu.power_state.default_state = "ON"
        cpu.power_model = CpuPowerModel(cpu.path())
        print(f"Integrated CpuPowerModel for CPU: {cpu.path()}")

    # Integrate L2 power model and add L2 cache if not already added
    if hasattr(system.cpu_cluster, 'l2'):
        l2_cache = system.cpu_cluster.l2
        l2_cache.power_state.default_state = "ON"
        l2_cache.power_model = L2PowerModel(l2_cache.path())
        print("L2 power model integrated.")
    else:
        if want_caches:
            print("Adding L2 cache to CPU cluster")
            system.cpu_cluster.addL2(system.cpu_cluster.clk_domain)
            print("L2 cache added to CPU cluster")
        else:
            print("Warning: L2 cache not found in cpu_cluster.")

    if args.enable_dvfs:
        print("DVFS is enabled. Initializing DVFSHandler...")
        system.dvfs_handler = DVFSHandler(
            enable=True,
            transition_latency="200us",
            core_ids_to_monitor=[0, 1, 2],
            sys_clk_domain=system.clk_domain,
            performance_levels=[
                "low:0.8GHz:0.8V",
                "medium:1.2GHz:1.0V",
                "high:1.8GHz:1.2V"
            ],
            domains=[]
        )
        print("DVFSHandler initialized.")

        # Add CPU domains to DVFSHandler
        for i, cpu in enumerate(system.cpu_cluster.cpus):
            cpu.clk_domain = SrcClockDomain(
                clock=performance_level["frequency"],
                voltage_domain=VoltageDomain(voltage=performance_level["voltage"])
            )
            cpu.clk_domain.domain_id = i + 1
            system.dvfs_handler.domains.append(cpu.clk_domain)
            print(f"Added CPU {i} to DVFSHandler with clock {performance_level['frequency']} and voltage {performance_level['voltage']}")

        # Link DVFS handler to CPU cluster
        system.cpu_cluster.dvfs_handler = system.dvfs_handler
        print(f"Attached DVFSHandler to CPU cluster: {system.cpu_cluster}")

        # Debugging: Print initial performance levels
        print("Initial performance levels set in DVFSHandler:")
        for level in system.dvfs_handler.performance_levels:
            print(level)

        # Debugging: Print initial clock domains
        print("Initial clock domains in DVFSHandler:")
        for domain in system.dvfs_handler.domains:
            print(f"Domain ID: {domain.domain_id}, Clock: {domain.clock}, Voltage: {domain.voltage_domain.voltage}")

    print("Adding caches...")
    # Ensure that addCaches does not add L1 caches again
    system.addCaches(want_caches, last_cache_level=2)
    
    # Print cache details
    if hasattr(system, 'cpu_cluster'):
        print("CPU cluster found. Checking for caches...")
        
        # Check for L1 caches
        l1_found = False
        for i, cpu in enumerate(system.cpu_cluster.cpus):
            if hasattr(cpu, 'icache') and hasattr(cpu, 'dcache'):
                l1_found = True
                print(f"L1 Caches for CPU {i}:")
                print(f"L1 I-Cache: {cpu.icache}")
                print(f"Size: {cpu.icache.size}")
                print(f"Associativity: {cpu.icache.assoc}")
                print(f"L1 D-Cache: {cpu.dcache}")
                print(f"Size: {cpu.dcache.size}")
                print(f"Associativity: {cpu.dcache.assoc}")
        
        if not l1_found:
            print("No L1 caches found in the system.")

        # Check for L2 cache
        if hasattr(system.cpu_cluster, 'l2'):
            print(f"L2 Cache: {system.cpu_cluster.l2}")
            print(f"L2 Cache Size: {system.cpu_cluster.l2.size}")
            print(f"L2 Cache Associativity: {system.cpu_cluster.l2.assoc}")
        else:
            print("No L2 cache found in the cpu_cluster.")
    else:
        print("No CPU cluster found in the system.")
    
    system.realview.setupBootLoader(system, SysPaths.binary)
    
    if args.dtb:
        print(f"Using DTB file: {args.dtb}")
        system.workload.dtb_filename = args.dtb
    else:
        print("Generating DTB...")
        system.workload.dtb_filename = os.path.join(m5.options.outdir, "system.dtb")
    system.generateDtb(system.workload.dtb_filename)

    if args.initrd:
        print(f"Using initrd: {args.initrd}")
        system.workload.initrd_filename = args.initrd

    kernel_cmd = [
        "console=ttyAMA0",
        "lpj=19988480",
        "norandmaps",
        f"root={args.root_device}",
        "rw",
        f"mem={args.mem_size}",
    ]
    print("Kernel command line:", " ".join(kernel_cmd))
    system.workload.command_line = " ".join(kernel_cmd)

    if args.with_pmu:
        print(f"Adding PMUs with PPI number: {args.pmu_ppi_number}")
        interrupt_numbers = [args.pmu_ppi_number] * args.num_cores
        system.cpu_cluster.addPMUs(interrupt_numbers)

    print("System creation complete.")
    return system

def run(args):
    cptdir = m5.options.outdir
    if args.checkpoint:
        print(f"Checkpoint directory: {cptdir}")
        while True:
            event = m5.simulate()
            exit_msg = event.getCause()
            if exit_msg == "checkpoint":
                print("Dropping checkpoint at tick %d" % m5.curTick())
                cpt_dir = os.path.join(m5.options.outdir, "cpt.%d" % m5.curTick())
                m5.checkpoint(os.path.join(cpt_dir))
                print("Checkpoint done.")
                
                # Add periodic stat dumps
                m5.stats.periodicStatDump(m5.ticks.fromSeconds(0.1))  # Dump stats every 0.1 seconds of simulated time

                # Dump stats at the end of the simulation
                m5.stats.dump()
                m5.stats.reset()                  
                
            else:
                print(f"{exit_msg} ({event.getCode()}) @ {m5.curTick()}")
                break
            
    else:
        while True:
            event = m5.simulate()
            exit_msg = event.getCause()
            print(f"{exit_msg} ({event.getCode()}) @ {m5.curTick()}")
            if exit_msg != "simulate":
                break
        m5.stats.dump()  # Ensure stats are dumped at the end of simulation
        m5.stats.reset()

# Checking the validity of the PPI (Peripheral Private Interrupt) number       
def arm_ppi_arg(int_num: int) -> int:
    int_num = int(int_num)
    if 16 <= int_num <= 31:
        return int_num
    raise ValueError(f"{int_num} is not a valid Arm PPI number")

def main():
    parser = argparse.ArgumentParser(epilog=__doc__)
    parser.add_argument("--performance-level", type=str, choices=list(performance_levels.keys()), default="high", help="Performance level for DVFS")
    parser.add_argument("--dtb", type=str, default=None, help="DTB file to load")
    parser.add_argument("--kernel", type=str, default=default_kernel, help="Linux kernel")
    parser.add_argument("--initrd", type=str, default=None, help="initrd/initramfs file to load")
    parser.add_argument("--disk-image", type=str, default=default_disk, help="Disk to instantiate")
    parser.add_argument("--root-device", type=str, default=default_root_device, help=f"OS device name for root partition (default: {default_root_device})")
    parser.add_argument("--script", type=str, default="", help="Linux bootscript")
    parser.add_argument("--cpu", type=str, choices=list(cpu_types.keys()), default="o3", help="CPU model to use")
    parser.add_argument("--cpu-freq", type=str, default="1.8GHz")
    parser.add_argument("--num-cores", type=int, default=4, help="Number of CPU cores")
    parser.add_argument("--mem-type", default="DDR4_2400_4x16", choices=ObjectList.mem_list.get_names(), help="type of memory to use")
    parser.add_argument("--mem-channels", type=int, default=1, help="number of memory channels")
    parser.add_argument("--mem-ranks", type=int, default=None, help="number of memory ranks per channel")
    parser.add_argument("--mem-size", action="store", type=str, default="8GB", help="Specify the physical memory size")
    parser.add_argument("--tarmac-gen", action="store_true", help="Write a Tarmac trace.")
    parser.add_argument("--tarmac-dest", choices=TarmacDump.vals, default="stdoutput", help="Destination for the Tarmac trace output. [Default: stdoutput]")
    parser.add_argument("--with-pmu", action="store_true", help="Add a PMU to each core in the cluster.")
    parser.add_argument("--pmu-ppi-number", type=arm_ppi_arg, default=23, help="The number of the PPI to use to connect each PMU to its core. Must be an integer and a valid PPI number (16 <= int_num <= 31).")
    parser.add_argument("--enable-dvfs", action="store_true", help="Enable DVFS")
    parser.add_argument("--caches", action="store_true", help="Instantiate caches")
    parser.add_argument("--restore", type=str, default=None)
    parser.add_argument("--checkpoint", action="store_true")
    args = parser.parse_args()

    root = Root(full_system=True)
    system = create(args)
    root.system = system

    # Instantiate the system
    if args.restore is not None:
        m5.instantiate(args.restore)
    else:
        m5.instantiate()

    if args.enable_dvfs and hasattr(system, 'dvfs_handler'):
        system.dvfs_handler.enable = True
        print("currentPerf_level:", system.dvfs_handler.currentPerf_level)
        try:
            dvfs_handler = system.dvfs_handler
            print("DVFSHandler attributes:", dir(dvfs_handler))
            
            if hasattr(dvfs_handler, "setPerformanceLevels"):
                print("Setting performance levels...")
                dvfs_handler.setPerformanceLevels(["low:0.8GHz:0.8V", "medium:1.2GHz:1.0V", "high:1.8GHz:1.2V"])
                print("Performance levels set successfully.")
            else:
                print("DVFSHandler doesn't have a setPerformanceLevels method.")

            if hasattr(dvfs_handler, "setCoreIdsToMonitor"):
                core_ids_to_monitor = [0, 1, 2]  # Adjust this list based on the number of cores you want to monitor
                print(f"Setting core IDs to monitor: {core_ids_to_monitor}")
                dvfs_handler.setCoreIdsToMonitor(core_ids_to_monitor)
                print("Core IDs set successfully.")
            else:
                print("DVFSHandler doesn't have a setCoreIdsToMonitor method.")

            if hasattr(dvfs_handler, "monitorWorkload"):
                print("Starting workload monitoring for each core...")
                for core_id in core_ids_to_monitor:
                    workload_name = f"core_{core_id}_workload"
                    dvfs_handler.monitorWorkload(core_id, workload_name)
                    print(f"Monitoring started for {workload_name} on core {core_id}")
            else:
                print("DVFSHandler doesn't have a monitorWorkload method.")

        except AttributeError as e:
            print(f"Error accessing DVFSHandler: {e}")
            print("System attributes:", dir(system))
        except Exception as e:
            print(f"Unexpected error: {e}")

    # Run the simulation
    run(args)

if __name__ == "__m5_main__":
    main()