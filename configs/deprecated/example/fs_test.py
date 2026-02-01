import argparse
import sys

import m5
from m5.defines import buildEnv
from m5.objects import *
from m5.util import addToPath, fatal, warn
from m5.util.fdthelper import *
from gem5.isas import ISA
from gem5.runtime import get_runtime_isa

addToPath("../../")

from ruby import Ruby

from common.FSConfig import *
from common.SysPaths import *
from common.Benchmarks import *
from common import Simulation
from common import CacheConfig
from common import CpuConfig
from common import MemConfig
from common import ObjectList
from common.Caches import *
from common import Options


def cmd_line_template():
    if args.command_line and args.command_line_file:
        print("Error: --command-line and --command-line-file are " "mutually exclusive")
        sys.exit(1)
    if args.command_line:
        return args.command_line
    if args.command_line_file:
        return open(args.command_line_file).read().strip()
    return None


def addOptions(parser):
    parser.add_argument(
        "--restore-from",
        type=str,
        default=None,
        help="Restore from checkpoint",
    )
    parser.add_argument("--dtb", type=str, default=None, help="DTB file to load")
    parser.add_argument("--kernel", type=str, required=True, help="Linux kernel")
    parser.add_argument(
        "--root",
        type=str,
        default="/dev/vda1",
        help="Specify the kernel CLI root= argument",
    )
    parser.add_argument(
        "--machine-type",
        type=str,
        choices=ObjectList.platform_list.get_names(),
        default="VExpress_GEM5",
        help="Hardware platform class",
    )
    parser.add_argument(
        "--disk",
        action="append",
        type=str,
        default=[],
        help="Disks to instantiate",
    )
    parser.add_argument(
        "--bootscript", type=str, default="", help="Linux bootscript"
    )  # Add this line
    parser.add_argument(
        "--cpu-type",
        type=str,
        choices=list(cpu_types.keys()),
        default="dvfs-timing",
        help="CPU simulation mode. Default: %(default)s",
    )
    parser.add_argument(
        "--kernel-init", type=str, default="/sbin/init", help="Override init"
    )
    parser.add_argument(
        "--caches",
        action="store_true",
        default=False,
        help="Instantiate caches",
    )
    parser.add_argument(
        "--last-cache-level",
        type=int,
        default=2,
        help="Last level of caches (e.g. 3 for L3)",
    )
    parser.add_argument(
        "--big-cpu-clock",
        type=str,
        default="2GHz",
        help="Big CPU clock frequency",
    )
    parser.add_argument(
        "--little-cpu-clock",
        type=str,
        default="1GHz",
        help="Little CPU clock frequency",
    )
    parser.add_argument(
        "--sim-quantum",
        type=str,
        default="1ms",
        help="Simulation quacpu_pathntum for parallel simulation. "
        "Default: %(default)s",
    )
    parser.add_argument(
        "--mem-size",
        type=str,
        default=default_mem_size,
        help="System memory size",
    )
    parser.add_argument(
        "--kernel-cmd",
        type=str,
        default=None,
        help="Custom Linux kernel command",
    )
    parser.add_argument(
        "--bootloader",
        action="append",
        help="executable file that runs before the --kernel",
    )
    parser.add_argument(
        "--kvm-userspace-gic",
        action="store_true",
        default=False,
        help="Use the gem5 GIC in a KVM simulation",
    )
    parser.add_argument(
        "-P",
        "--param",
        action="append",
        default=[],
        help="Set a SimObject parameter relative to the root node. "
        "An extended Python multi range slicing syntax can be used "
        "for arrays. For example: "
        "'system.cpu[0,1,3:8:2].max_insts_all_threads = 42' "
        "sets max_insts_all_threads for cpus 0, 1, 3, 5 and 7 "
        "Direct parameters of the root object are not accessible, "
        "only parameters of its children.",
    )
    parser.add_argument("--vio-9p", action="store_true", help=Options.vio_9p_help)
    parser.add_argument(
        "--dtb-gen",
        action="store_true",
        help="Doesn't run simulation, it generates a DTB only",
    )

    # **********Said Changes**********#
    parser.add_argument(
        "--power-models",
        action="store_true",
        default=False,
        help="Add power models to the simulated system. Only "
        "works with 'timing' CPU-models.",
    )
    parser.add_argument(
        "--stat-freq",
        type=float,
        default=1.0,
        help="How often (in seconds) to dump stats. Accepts "
        "scientific notation, e.g. 1.0E-3",
    )
    parser.add_argument(
        "--example-power",
        action="store_true",
        default=False,
        help="Use the very basic, example power models " "provided in `fs_power.py`.",
    )
    parser.add_argument(
        "--pmus",
        action="store_true",
        default=False,
        help="Enable PMU events for the simulated system."
        " Which events are counted can be controlled"
        " through the --pmu-events flag.",
    )
    # *****************End Said Changes **************#
    return parser


def build_test_system(np):
    cmdline = cmd_line_template()
    isa = get_runtime_isa()
    
    # Incorporate the bootscript if provided
    if args.bootscript:
        bootscript_content = open(args.bootscript).read().strip()
        if cmdline:
            cmdline += f" {bootscript_content}"
        else:
            cmdline = bootscript_content
    
    # Ensure ISA is ARM, otherwise exit
    if isa != ISA.ARM:
        fatal("This test system is configured for ARM ISA only.")

    elif isa == ISA.ARM:
        test_sys = makeArmSystem(
            test_mem_mode,
            args.machine_type,
            np,
            bm[0],
            args.dtb_filename,
            bare_metal=args.bare_metal,
            cmdline=cmdline,
            external_memory=args.external_memory_system,
            ruby=args.ruby,
            vio_9p=args.vio_9p,
            bootloader=args.bootloader,
        )
        if args.enable_context_switch_stats_dump:
            test_sys.enable_context_switch_stats_dump = True

            # THEAS Algorithm with DVFS is only Integrated for ARM ISA from here #
            # Define multiple performance levels for DVFS
            performance_levels = [
                ("1.2GHz", "0.9V"),
                ("1.7GHz", "1.0V"),
                ("2.2GHz", "1.1V"),
            ]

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
            # Check if DVFSHandler has the setPerformanceLevels method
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
            ScheduletheasAlgorithmEvent(dvfs_handler, "500us")
            # Reduced period for more frequent adjustments

            print("Beginning simulation!")
            exit_event = m5.simulate()
            print(
                "Exiting @ tick %i because %s" % (m5.curTick(), exit_event.getCause())
            )

    #############The Changes End here################

    else:
        fatal("Incapable of building %s full system!", isa.name)

    # Set the cache line size for the entire system
    test_sys.cache_line_size = args.cacheline_size

    # Create a top-level voltage domain
    test_sys.voltage_domain = VoltageDomain(voltage=args.sys_voltage)

    # Create a source clock for the system and set the clock period
    test_sys.clk_domain = SrcClockDomain(
        clock=args.sys_clock, voltage_domain=test_sys.voltage_domain
    )

    # Create a CPU voltage domain
    test_sys.cpu_voltage_domain = VoltageDomain()

    # Create a source clock for the CPUs and set the clock period
    test_sys.cpu_clk_domain = SrcClockDomain(
        clock=args.cpu_clock, voltage_domain=test_sys.cpu_voltage_domain
    )

    if buildEnv["USE_RISCV_ISA"]:
        test_sys.workload.bootloader = args.kernel
    elif args.kernel is not None:
        test_sys.workload.object_file = binary(args.kernel)

    if args.script is not None:
        test_sys.readfile = args.script

    test_sys.init_param = args.init_param

    # For now, assign all the CPUs to the same clock domain
    test_sys.cpu = [
        TestCPUClass(clk_domain=test_sys.cpu_clk_domain, cpu_id=i) for i in range(np)
    ]

    if args.ruby:
        bootmem = getattr(test_sys, "_bootmem", None)
        Ruby.create_system(
            args, True, test_sys, test_sys.iobus, test_sys._dma_ports, bootmem
        )

        # Create a seperate clock domain for Ruby
        test_sys.ruby.clk_domain = SrcClockDomain(
            clock=args.ruby_clock, voltage_domain=test_sys.voltage_domain
        )

        # Connect the ruby io port to the PIO bus,
        # assuming that there is just one such port.
        test_sys.iobus.mem_side_ports = test_sys.ruby._io_port.in_ports

        for i, cpu in enumerate(test_sys.cpu):
            #
            # Tie the cpu ports to the correct ruby system ports
            #
            cpu.clk_domain = test_sys.cpu_clk_domain
            cpu.createThreads()
            cpu.createInterruptController()

            test_sys.ruby._cpu_ports[i].connectCpuPorts(cpu)

    else:
        if args.caches or args.l2cache:
            # By default the IOCache runs at the system clock
            test_sys.iocache = IOCache(addr_ranges=test_sys.mem_ranges)
            test_sys.iocache.cpu_side = test_sys.iobus.mem_side_ports
            test_sys.iocache.mem_side = test_sys.membus.cpu_side_ports
        elif not args.external_memory_system:
            test_sys.iobridge = Bridge(delay="50ns", ranges=test_sys.mem_ranges)
            test_sys.iobridge.cpu_side_port = test_sys.iobus.mem_side_ports
            test_sys.iobridge.mem_side_port = test_sys.membus.cpu_side_ports

        # Sanity check
        if args.simpoint_profile:
            if not ObjectList.is_noncaching_cpu(TestCPUClass):
                fatal("SimPoint generation should be done with atomic cpu")
            if np > 1:
                fatal("SimPoint generation not supported with more than one CPUs")

        for i in range(np):
            if args.simpoint_profile:
                test_sys.cpu[i].addSimPointProbe(args.simpoint_interval)
            if args.checker:
                test_sys.cpu[i].addCheckerCpu()
            if not ObjectList.is_kvm_cpu(TestCPUClass):
                if args.bp_type:
                    bpClass = ObjectList.bp_list.get(args.bp_type)
                    test_sys.cpu[i].branchPred = bpClass()
                if args.indirect_bp_type:
                    IndirectBPClass = ObjectList.indirect_bp_list.get(
                        args.indirect_bp_type
                    )
                    test_sys.cpu[i].branchPred.indirectBranchPred = IndirectBPClass()
            test_sys.cpu[i].createThreads()

        # If elastic tracing is enabled when not restoring from checkpoint and
        # when not fast forwarding using the atomic cpu, then check that the
        # TestCPUClass is DerivO3CPU or inherits from DerivO3CPU. If the check
        # passes then attach the elastic trace probe.
        # If restoring from checkpoint or fast forwarding, the code that does this for
        # FutureCPUClass is in the Simulation module. If the check passes then the
        # elastic trace probe is attached to the switch CPUs.
        if (
            args.elastic_trace_en
            and not (args.checkpoint_restore or args.fast_forward)
            and not args.arm_restore_from_cpulog
        ):
            CpuConfig.config_etrace(TestCPUClass, test_sys.cpu, args)

        CacheConfig.config_cache(args, test_sys)

        MemConfig.config_mem(args, test_sys)

        if args.checkpoint_dir:
            src_checkpoint_dir = m5.options.outdir
            m5.options.outdir = args.checkpoint_dir
            m5.instantiate(args.checkpoint_restore)
            m5.options.outdir = src_checkpoint_dir
        else:
            m5.instantiate()

        if args.wait_gdb:
            for i in range(np):
                test_sys.cpu[i].wait_for_remote_gdb = True

    return test_sys


# Define the build_drive_system function
def build_drive_system(np):
    # driver system CPU is always simple, so is the memory
    DriveCPUClass = AtomicSimpleCPU
    drive_mem_mode = "atomic"
    DriveMemClass = SimpleMemory

    cmdline = cmd_line_template()
    if buildEnv["USE_ARM_ISA"]:
        drive_sys = makeArmSystem(
            drive_mem_mode,
            args.machine_type,
            np,
            bm[1],
            args.dtb_filename,
            cmdline=cmdline,
        )

    # Create a top-level voltage domain
    drive_sys.voltage_domain = VoltageDomain(voltage=args.sys_voltage)

    # Create a source clock for the system and set the clock period
    drive_sys.clk_domain = SrcClockDomain(
        clock=args.sys_clock, voltage_domain=drive_sys.voltage_domain
    )

    # Create a CPU voltage domain
    drive_sys.cpu_voltage_domain = VoltageDomain()

    # Create a source clock for the CPUs and set the clock period
    drive_sys.cpu_clk_domain = SrcClockDomain(
        clock=args.cpu_clock, voltage_domain=drive_sys.cpu_voltage_domain
    )

    drive_sys.cpu = DriveCPUClass(clk_domain=drive_sys.cpu_clk_domain, cpu_id=0)
    drive_sys.cpu.createThreads()
    drive_sys.cpu.createInterruptController()
    drive_sys.cpu.connectBus(drive_sys.membus)
    if args.kernel is not None:
        drive_sys.workload.object_file = binary(args.kernel)

    if ObjectList.is_kvm_cpu(DriveCPUClass):
        drive_sys.kvm_vm = KvmVM()

    drive_sys.iobridge = Bridge(delay="50ns", ranges=drive_sys.mem_ranges)
    drive_sys.iobridge.cpu_side_port = drive_sys.iobus.mem_side_ports
    drive_sys.iobridge.mem_side_port = drive_sys.membus.cpu_side_ports

    # Create the appropriate memory controllers and connect them to the memory bus
    drive_sys.mem_ctrls = [DriveMemClass(range=r) for r in drive_sys.mem_ranges]
    for i in range(len(drive_sys.mem_ctrls)):
        drive_sys.mem_ctrls[i].port = drive_sys.membus.mem_side_ports

    drive_sys.init_param = args.init_param

    return drive_sys


# Deprecation warning
warn("The fs.py script is deprecated. It will be removed in future releases of gem5.")

# Argument parsing
parser = argparse.ArgumentParser()
Options.addCommonOptions(parser)
Options.addFSOptions(parser)

# Ruby specific and protocol specific args
if "--ruby" in sys.argv:
    Ruby.define_options(parser)

args = parser.parse_args()

# Set up the system under test
(TestCPUClass, test_mem_mode, FutureClass) = Simulation.setCPUClass(args)
TestMemClass = Simulation.setMemClass(args)

# Benchmark setup
if args.benchmark:
    try:
        bm = Benchmarks[args.benchmark]
    except KeyError:
        print(f"Error benchmark {args.benchmark} has not been defined.")
        print(f"Valid benchmarks are: {DefinedBenchmarks}")
        sys.exit(1)
else:
    if args.dual:
        bm = [
            SysConfig(
                disks=args.disk_image,
                rootdev=args.root_device,
                mem=args.mem_size,
                os_type=args.os_type,
            ),
            SysConfig(
                disks=args.disk_image,
                rootdev=args.root_device,
                mem=args.mem_size,
                os_type=args.os_type,
            ),
        ]
    else:
        bm = [
            SysConfig(
                disks=args.disk_image,
                rootdev=args.root_device,
                mem=args.mem_size,
                os_type=args.os_type,
            )
        ]

np = args.num_cpus

# Build systems
test_sys = build_test_system(np)

# Determine simulation configuration
if len(bm) == 2:
    drive_sys = build_drive_system(np)
    root = makeDualRoot(True, test_sys, drive_sys, args.etherdump)
elif len(bm) == 1 and args.dist:
    root = makeDistRoot(
        test_sys,
        args.dist_rank,
        args.dist_size,
        args.dist_server_name,
        args.dist_server_port,
        args.dist_sync_repeat,
        args.dist_sync_start,
        args.ethernet_linkspeed,
        args.ethernet_linkdelay,
        args.etherdump,
    )
elif len(bm) == 1:
    root = Root(full_system=True, system=test_sys)
else:
    print("Error I don't know how to create more than 2 systems.")
    sys.exit(1)

# KVM CPU check
if ObjectList.is_kvm_cpu(TestCPUClass) or ObjectList.is_kvm_cpu(FutureClass):
    root.sim_quantum = int(1e9)  # 1 ms

# Time synchronization
if args.timesync:
    root.time_sync_enable = True

# Frame capture
if args.frame_capture:
    VncServer.frame_capture = True

# ARM ISA specific checks
if buildEnv["USE_ARM_ISA"] and not args.bare_metal and not args.dtb_filename:
    if args.machine_type not in [
        "VExpress_GEM5",
        "VExpress_GEM5_V1",
        "VExpress_GEM5_V2",
        "VExpress_GEM5_Foundation",
    ]:
        warn(
            "Can only correctly generate a dtb for VExpress_GEM5_* platforms, unless custom hardware models have been equipped with generation functionality."
        )

    # Generate a Device Tree
    for sysname in ("system", "testsys", "drivesys"):
        if hasattr(root, sysname):
            sys = getattr(root, sysname)
            sys.workload.dtb_filename = os.path.join(
                m5.options.outdir, f"{sysname}.dtb"
            )
            sys.generateDtb(sys.workload.dtb_filename)

# GDB wait
if args.wait_gdb:
    test_sys.workload.wait_for_remote_gdb = True

# Set work count options and run simulation
Simulation.setWorkCountOptions(test_sys, args)
Simulation.run(args, root, test_sys, FutureClass)


def main():
    parser = argparse.ArgumentParser(
        description="Additon of the parser for the DVFSHandler and power models.")
    addOptions(parser)
    options = parser.parse_args()
    root = build(options)
    root.apply_config(options.param)
    instantiate(options)
    if options.example_power:
        print("*" * 70)
        print("WARNING: The power numbers generated by this script are "
              "examples. They are not representative of any particular "
              "implementation or process.")
        print("*" * 70)
    print("A" * 80)
#    print(root.system.bigCluster.getStatGroups())
#    print(dir(root.system.bigCluster.cpus[0]))
#    print(root.system.bigCluster.cpus[0]._parent)
#    print("root.system.bigCluster.getStatGroups():",
#          root.system.bigCluster.getStatGroups())
#    print("root.system.bigCluster.getStats():",
#          root.system.bigCluster.getStats())
#    print("root.system.bigCluster.cpus[0].getStats() details:")
#    for thing in root.system.bigCluster.cpus[0].getStats():
#        print('\t', dir(thing))
#        print("\t\tname:", thing.name, "\n\t\tdesc:", thing.desc)
    m5.stats.periodicStatDump(m5.ticks.fromSeconds(options.stat_freq))
    run()


if __name__ == "__m5_main__":
    main()