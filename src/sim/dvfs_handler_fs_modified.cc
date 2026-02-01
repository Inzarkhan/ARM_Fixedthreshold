
#include "sim/dvfs_handler.hh"

#include <set>
#include <utility>
#include "base/trace.hh"
#include "debug/DVFS.hh"
#include "params/DVFSHandler.hh"
#include "sim/serialize.hh"
#include "sim/stat_control.hh"
#include "sim/voltage_domain.hh"
#include "sim/system.hh"
#include "dvfs_handler.hh"

#include "sim/sim_object.hh" // Add this include statement

namespace gem5
{

    //
    //
    // DVFSHandler methods implementation
    //

    DVFSHandler::DVFSHandler(const Params &p)
        : SimObject(p),
          sysClkDomain(p.sys_clk_domain),
          enableHandler(p.enable),
          _transLatency(p.transition_latency)
    {
        // Check supplied list of domains for sanity and add them to the
        // domain ID -> domain* hash
        for (auto dit = p.domains.begin(); dit != p.domains.end(); ++dit)
        {
            SrcClockDomain *d = *dit;
            DomainID domain_id = d->domainID();

            fatal_if(sysClkDomain == d, "DVFS: Domain config list has a "
                                        "system clk domain entry");
            fatal_if(domain_id == SrcClockDomain::emptyDomainID,
                     "DVFS: Controlled domain %s needs to have a properly "
                     " assigned ID.\n",
                     d->name());

            auto entry = std::make_pair(domain_id, d);
            bool new_elem = domains.insert(entry).second;
            fatal_if(!new_elem, "DVFS: Domain %s with ID %d does not have a "
                                "unique ID.\n",
                     d->name(), domain_id);

            // Create a dedicated event slot per known domain ID
            UpdateEvent *event = &updatePerfLevelEvents[domain_id];
            event->domainIDToSet = d->domainID();

            // Add domain ID to the list of domains
            domainIDList.push_back(d->domainID());
        }
        UpdateEvent::dvfsHandler = this;
    }

    DVFSHandler *DVFSHandler::UpdateEvent::dvfsHandler;

    DVFSHandler::DomainID
    DVFSHandler::domainID(uint32_t index) const
    {
        fatal_if(index >= numDomains(), "DVFS: Requested index out of "
                                        "bound, max value %d\n",
                 (domainIDList.size() - 1));

        assert(domains.find(domainIDList[index]) != domains.end());

        return domainIDList[index];
    }

    bool
    DVFSHandler::validDomainID(DomainID domain_id) const
    {
        assert(isEnabled());
        // This is ensure that the domain id as requested by the software is
        // availabe in the handler.
        if (domains.find(domain_id) != domains.end())
            return true;
        warn("DVFS: invalid domain ID %d, the DVFS handler does not handle this "
             "domain\n",
             domain_id);
        return false;
    }

    bool
    DVFSHandler::perfLevel(DomainID domain_id, uint32_t perf_level)
    {
        assert(isEnabled());

        DPRINTF(DVFS, "DVFS: setPerfLevel domain %d -> %d\n", domain_id, perf_level);

        auto d = findDomain(domain_id);
        if (!d->validPerfLevel(perf_level))
        {
            warn("DVFS: invalid performance level %d for domain ID %d, request "
                 "ignored\n",
                 perf_level, domain_id);
            return false;
        }

        UpdateEvent *update_event = &updatePerfLevelEvents[domain_id];
        // Drop an old DVFS change request once we have established that this is a
        // reasonable request
        if (update_event->scheduled())
        {
            DPRINTF(DVFS, "DVFS: Overwriting the previous DVFS event.\n");
            deschedule(update_event);
        }

        update_event->perfLevelToSet = static_cast<PerfLevel>(perf_level);

        // State changes that restore to the current state (and / or overwrite a not
        // yet completed in-flight request) will be squashed
        if (d->perfLevel() == perf_level)
        {
            DPRINTF(DVFS, "DVFS: Ignoring ineffective performance level change "
                          "%d -> %d\n",
                    d->perfLevel(), perf_level);
            return false;
        }

        // At this point, a new transition will certainly take place -> schedule
        Tick when = curTick() + _transLatency;
        DPRINTF(DVFS, "DVFS: Update for perf event scheduled for %ld\n", when);

        schedule(update_event, when);
        return true;
    }

    //***************** THEAS Modifications *************************//

    // class StatsInC
    // {
    //     std::vector<float> values;
    //     std::vector<float> ipc;Concordia University
    //     statsInC(char * Statsfilepath)
    //     {
    //         //Open the statsfilepath file
    //         //Pharse lines
    //         // read each line
    //         // check variable : is it value, ipc, ...
    //         char[20] item=""
    //         if (item=="value")
    //         {
    //             values.push(value)
    //         }
    //         else if (item=="ipc")
    //         {
    //             ipc.push(value)
    //         }
    //         //else .......

    //     }
    // }

    class StatsInC
    {
    public:
        // double demandMissRate;
        // double demandAvgMissLatency;
        // double instructionRate;
        // double fetchRate;


        double ipc;
        double instructionRate;
        double fetchRate;


        StatsInC(const std::string &Statsfilepath)
        {
            std::ifstream file(Statsfilepath);
            std::string line;
            while (std::getline(file, line))
            {
                std::istringstream iss(line);
                std::string key;
                double value;
                if (!(iss >> key >> value))
                {
                    break;
                } // error

               
                // if (key == "system.bigCluster.cpus0.dcache.demandMissRate::total")

                if (key == "system.cpu.commitStats0.ipc")

                {
                    ipc = value;
                }

                else if (key == "system.cpu.executeStats0.instRate")
                {
                    instructionRate = value;
                }
                else if (key == "system.cpu.fetchStats0.fetchRate")
                {
                    fetchRate = value;
                }
                // else .......
            }
        }
    };

    // void
    // DVFSHandler::monitorWorkload()
    // {
    //     // Get the workload statistics for the specified cores
    //     std::vector<Stats::Value> workloadStats;
    //     for (auto coreId : coreIdsToMonitor) {
    //         workloadStats.push_back(system->getCPUWorkloadStats(coreId));
    //     }

    //     // Analyze the workload statistics and determine if DVFS adjustment is needed
    //     // (Implementation details will depend on your THEAS algorithm)
    //     bool shouldAdjustDVFS = analyzeDVFSNeed(workloadStats);

    //     // If DVFS adjustment is needed, call adjustDVFS()
    //     if (shouldAdjustDVFS) {
    //         adjustDVFS();
    //     }
    // }

    void
    DVFSHandler::monitorWorkload()
    {
        // Parse the stats.txt file
        StatsInC stats("./m5out/stats.txt");

        // Get the workload statistics for the specified cores
        std::vector<double> workloadStats;
        workloadStats.push_back(stats.ipc);
        workloadStats.push_back(stats.fetchRate);

        // Define the thresholds for the cores
        double core0Threshold = 0.605246; // Define this value
        double core1Threshold = 0.254656; // Define this value

        // Analyze the workload statistics and determine if DVFS adjustment is needed
        for (auto coreId : coreIdsToMonitor)
        {
            double ipc = workloadStats[0];
            double fetchRate = workloadStats[1];

            // If the demand miss rate or average miss latency are above the thresholds,
            // adjust the DVFS settings of the core
            if ((coreId == 0 && (ipc > core0Threshold || ipc > core0Threshold)) ||
                (coreId == 1 && (fetchRate > core1Threshold || fetchRate > core1Threshold)))
            {
                // Adjust the DVFS settings of the core
                adjustDVFS(coreId);
            }
        }
    }

    // DVFSHandler::DVFSHandler()
    //     : SimObject(Params())
    // {
    //     // Initialize the currentPerfLevels map, if necessary.
    //     // For example, if you have 4 cores and they all start at the MEDIUM performance level:
    //     for (unsigned int coreId = 0; coreId < 4; ++coreId) {
    //         currentPerfLevels[coreId] = MEDIUM;
    //     }
    // }

    DVFSHandler::PerfLevel DVFSHandler::currentPerfLevel(unsigned int coreId) const
    {
        // Get the current performance level of the specified core from the map
        try
        {
            return currentPerfLevels.at(coreId);
        }
        catch (std::out_of_range &)
        {
            // If the coreId is not found in the map, handle the error.
            // For example, you might return a default performance level, or throw a more specific exception.
            throw std::invalid_argument("Invalid core ID");
        }
    }

    void
    DVFSHandler::adjustDVFS(unsigned int coreId)
    {
        // Get the current performance level of the core
        PerfLevel currentLevel = this->currentPerfLevel(coreId);

        // Determine the new performance level based on the workload statistics
        PerfLevel newPerfLevel = determinePerfLevel(coreId);

        // If the new performance level is different from the current performance level,
        // adjust the frequency and voltage of the core
        if (newPerfLevel != currentLevel)
        {
            // Get the clock domain for the specified core
            SrcClockDomain *domain = findDomain(coreId);

            // Set the new voltage and frequency
            double newVoltage = 1.1;   // Get this value from your voltage table
            double newFrequency = 2.0; // Get this value from your frequency table

            domain->voltageDomain()->perfLevel(newPerfLevel);
            // domain->setClockFrequency(newFrequency); // Use the appropriate method to set the frequency

            // Update the currentPerfLevels map
            currentPerfLevels[coreId] = newPerfLevel;
        }
    }

    int DVFSHandler::numPerfLevels(int domain_id) const
    {
        // Since you have three performance levels: LOW, MEDIUM, and HIGH
        return 3;
    }

    DVFSHandler::PerfLevel
    DVFSHandler::determinePerfLevel(DomainID domain_id)
    {
        // Example logic - replace with actual THEAS algorithm
        double utilization = resourceUtilization[domain_id];
        double energyProfile = taskEnergyProfiles[domain_id];

        // Dummy decision making - replace with actual THEAS algorithm logic
        if (utilization > 0.7)
        {
            return DVFSHandler::PerfLevel::HIGH;
        }
        else if (utilization > 0.4)
        {
            return DVFSHandler::PerfLevel::MEDIUM;
        }
        else
        {
            return DVFSHandler::PerfLevel::LOW;
        }
    }

    void DVFSHandler::setPerformanceLevels(const std::map<std::string, std::pair<std::string, std::string>> &levels)
    {
        for (const auto &level : levels)
        {
            const std::string &name = level.first;
            const std::string &frequency = level.second.first;
            const std::string &voltage = level.second.second;
            // Convert name from string to PerfLevel
            PerfLevel perfLevel;
            if (name == "LOW")
            {
                perfLevel = LOW;
            }
            else if (name == "MEDIUM")
            {
                perfLevel = MEDIUM;
            }
            else if (name == "HIGH")
            {
                perfLevel = HIGH;
            }
            else
            {
                // Handle error: unknown performance level
                continue;
            }
            // Convert frequency and voltage from strings to the appropriate data type
            // and set the performance level
            performance_levels[perfLevel] = {frequency, voltage};
        }
    }

    // ****************** End THEAS Modifications**************///

    void
    DVFSHandler::UpdateEvent::updatePerfLevel()
    {
        // Perform explicit stats dump for power estimation before performance
        // level migration
        statistics::dump();
        statistics::reset();

        // Update the performance level in the clock domain
        auto d = dvfsHandler->findDomain(domainIDToSet);
        assert(d->perfLevel() != perfLevelToSet);

        d->perfLevel(perfLevelToSet);
    }

    double
    DVFSHandler::voltageAtPerfLevel(DomainID domain_id, PerfLevel perf_level) const
    {
        VoltageDomain *d = findDomain(domain_id)->voltageDomain();
        assert(d);
        PerfLevel n = static_cast<PerfLevel>(d->numVoltages());
        if (perf_level < n)
            return d->voltage(perf_level);

        // Request outside of the range of the voltage domain
        if (n == 1)
        {
            DPRINTF(DVFS, "DVFS: Request for perf-level %i for single-point "
                          "voltage domain %s.  Returning voltage at level 0: %.2f "
                          "V\n",
                    perf_level, d->name(), d->voltage(0));
            // Special case for single point voltage domain -> same voltage for
            // all points
            return d->voltage(0);
        }

        warn("DVFSHandler %s reads illegal voltage level %u from "
             "VoltageDomain %s. Returning 0 V\n",
             name(), perf_level, d->name());
        return 0.;
    }

    void
    DVFSHandler::serialize(CheckpointOut &cp) const
    {
        // This is to ensure that the handler status is maintained during the
        // entire simulation run and not changed from command line during checkpoint
        // and restore
        SERIALIZE_SCALAR(enableHandler);

        // Pull out the hashed data structure into easy-to-serialise arrays;
        // ensuring that the data associated with any pending update event is saved
        std::vector<DomainID> domain_ids;
        std::vector<PerfLevel> perf_levels;
        std::vector<Tick> whens;
        for (const auto &ev_pair : updatePerfLevelEvents)
        {
            DomainID id = ev_pair.first;
            const UpdateEvent *event = &ev_pair.second;

            assert(id == event->domainIDToSet);
            domain_ids.push_back(id);
            perf_levels.push_back(event->perfLevelToSet);
            whens.push_back(event->scheduled() ? event->when() : 0);
        }
        SERIALIZE_CONTAINER(domain_ids);
        SERIALIZE_CONTAINER(perf_levels);
        SERIALIZE_CONTAINER(whens);
    }

    void
    DVFSHandler::unserialize(CheckpointIn &cp)
    {
        bool temp = enableHandler;

        UNSERIALIZE_SCALAR(enableHandler);

        if (temp != enableHandler)
        {
            warn("DVFS: Forcing enable handler status to unserialized value of %d",
                 enableHandler);
        }

        // Reconstruct the map of domain IDs and their scheduled events
        std::vector<DomainID> domain_ids;
        std::vector<PerfLevel> perf_levels;
        std::vector<Tick> whens;
        UNSERIALIZE_CONTAINER(domain_ids);
        UNSERIALIZE_CONTAINER(perf_levels);
        UNSERIALIZE_CONTAINER(whens);

        for (size_t i = 0; i < domain_ids.size(); ++i)
        {
            ;
            UpdateEvent *event = &updatePerfLevelEvents[domain_ids[i]];

            event->domainIDToSet = domain_ids[i];
            event->perfLevelToSet = perf_levels[i];

            // Schedule all previously scheduled events
            if (whens[i])
                schedule(event, whens[i]);
        }
        UpdateEvent::dvfsHandler = this;
    }

} // namespace gem5
