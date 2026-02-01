#include "sim/dvfs_handler.hh"
#include <iostream> 
#include <set>
#include <utility>

#include "base/trace.hh"
#include "debug/DVFS.hh"
#include "params/DVFSHandler.hh"
#include "sim/serialize.hh"
#include "sim/stat_control.hh"
#include "sim/voltage_domain.hh"
#include <numeric>

#include "pybind11/pybind11.h"
#include "pybind11/stl.h"

namespace gem5
{

    DVFSHandler *DVFSHandler::UpdateEvent::dvfsHandler;

    DVFSHandler::DVFSHandler(const Params &p)
        : SimObject(p),
          enableHandler(p.enable),
          coreIdsToMonitor(p.core_ids_to_monitor),
          performanceLevels(p.performance_levels),
          sysClkDomain(p.sys_clk_domain),
          _transLatency(p.transition_latency),
          currentPerf_level(LOW)
    //   domains()
    //   domainIDList.push_back(d->domainID());
    {
        for (auto dit = p.domains.begin(); dit != p.domains.end(); ++dit)
        {
            SrcClockDomain *d = *dit;
            DomainID domain_id = d->domainID();

            fatal_if(sysClkDomain == d, "DVFS: Domain config list has a system clk domain entry");
            fatal_if(domain_id == SrcClockDomain::emptyDomainID,
                     "DVFS: Controlled domain %s needs to have a properly assigned ID.\n", d->name());

            auto entry = std::make_pair(domain_id, d);
            bool new_elem = domains.insert(entry).second;
            fatal_if(!new_elem, "DVFS: Domain %s with ID %d does not have a unique ID.\n", d->name(), domain_id);

            UpdateEvent *event = &updatePerfLevelEvents[domain_id];
            event->domainIDToSet = d->domainID();

            domainIDList.push_back(d->domainID());
        }
        UpdateEvent::dvfsHandler = this;
    }

    DVFSHandler::UpdateEvent::UpdateEvent()
        : Event(DVFS_Update_Pri), domainIDToSet(0), perfLevelToSet(0)
    {
    }

    DVFSHandler::DomainID
    DVFSHandler::domainID(uint32_t index) const
    {
        fatal_if(index >= numDomains(), "DVFS: Requested index out of bound, max value %d\n", (domainIDList.size() - 1));
        assert(domains.find(domainIDList[index]) != domains.end());
        return domainIDList[index];
    }

    bool
    DVFSHandler::validDomainID(DomainID domain_id) const
    {
        assert(isEnabled());
        if (domains.find(domain_id) != domains.end())
            return true;
        warn("DVFS: invalid domain ID %d, the DVFS handler does not handle this domain\n", domain_id);
        return false;
    }

    //******Changes Produced ************/

    
void DVFSHandler::setPerformanceLevels()

    {

        std::cout << "First link established" << std::endl;
        
    }

    void
    DVFSHandler::setCoreIdsToMonitor(const std::vector<uint32_t> &core_ids)
    {
        coreIdsToMonitor = core_ids;
        DPRINTF(DVFS, "Core IDs to monitor set: %s\n",
                std::accumulate(core_ids.begin(), core_ids.end(), std::string(),
                                [](const std::string &a, const uint32_t &b)
                                {
                                    return a + (a.length() > 0 ? ", " : "") + std::to_string(b);
                                })
                    .c_str());
    }

    void
    DVFSHandler::monitorWorkload(uint32_t core_id, const std::string &workload)
    {
        DPRINTF(DVFS, "Monitoring workload for core %d: %s\n", core_id, workload.c_str());
        // Implement the logic to monitor workload for a specific core
    }

    //*********End of Changes************/

    std::vector<uint32_t>
    DVFSHandler::determineNewCoresBasedOnMetrics()
    {
        // Implement the logic to determine new cores based on metrics
        return std::vector<uint32_t>(); // Placeholder return value
    }

    bool
    DVFSHandler::perfLevel(DomainID domain_id, PerfLevel perf_level)
    {
        assert(isEnabled());

        DPRINTF(DVFS, "DVFS: setPerfLevel domain %d -> %d\n", domain_id, perf_level);

        auto d = findDomain(domain_id);
        if (!d->validPerfLevel(perf_level))
        {
            warn("DVFS: invalid performance level %d for domain ID %d, request ignored\n", perf_level, domain_id);
            return false;
        }

        UpdateEvent *update_event = &updatePerfLevelEvents[domain_id];
        if (update_event->scheduled())
        {
            DPRINTF(DVFS, "DVFS: Overwriting the previous DVFS event.\n");
            deschedule(update_event);
        }

        update_event->perfLevelToSet = perf_level;

        if (d->perfLevel() == perf_level)
        {
            DPRINTF(DVFS, "DVFS: Ignoring ineffective performance level change %d -> %d\n", d->perfLevel(), perf_level);
            return false;
        }

        Tick when = curTick() + _transLatency;
        DPRINTF(DVFS, "DVFS: Update for perf event scheduled for %ld\n", when);

        schedule(update_event, when);
        return true;
    }

    DVFSHandler::PerfLevel
    DVFSHandler::perfLevel(DomainID domain_id) const
    {
        assert(isEnabled());
        return findDomain(domain_id)->perfLevel();
    }

    void
    DVFSHandler::UpdateEvent::updatePerfLevel()
    {
        statistics::dump();
        statistics::reset();

        auto d = dvfsHandler->findDomain(domainIDToSet);
        assert(d->perfLevel() != perfLevelToSet);

        d->perfLevel(perfLevelToSet);
    }

    double
    DVFSHandler::voltageAtPerfLevel(DomainID domain_id, PerfLevel perf_level) const
    {
        VoltageDomain *d = findDomain(domain_id)->voltageDomain();
        assert(d);
        PerfLevel n = d->numVoltages();
        if (perf_level < n)
            return d->voltage(perf_level);

        if (n == 1)
        {
            DPRINTF(DVFS, "DVFS: Request for perf-level %i for single-point voltage domain %s. Returning voltage at level 0: %.2f V\n", perf_level, d->name(), d->voltage(0));
            return d->voltage(0);
        }

        warn("DVFSHandler %s reads illegal voltage level %u from VoltageDomain %s. Returning 0 V\n", name(), perf_level, d->name());
        return 0.;
    }

    SrcClockDomain *
    DVFSHandler::findDomain(DomainID domain_id) const
    {
        auto it = domains.find(domain_id);
        panic_if(it == domains.end(), "DVFS: Could not find a domain for ID %d.\n", domain_id);
        return it->second;
    }

    DVFSHandler::PerfLevel
    DVFSHandler::numPerfLevels(PerfLevel domain_id) const
    {
        return findDomain(static_cast<DomainID>(domain_id))->numPerfLevels();
    }

    Tick
    DVFSHandler::clkPeriodAtPerfLevel(DomainID domain_id, PerfLevel perf_level) const
    {
        SrcClockDomain *d = findDomain(domain_id);
        assert(d);
        PerfLevel n = d->numPerfLevels();
        if (perf_level < n)
            return d->clkPeriodAtPerfLevel(perf_level);

        warn("DVFSHandler %s reads illegal frequency level %u from SrcClockDomain %s. Returning 0\n", name(), perf_level, d->name());
        return Tick(0);
    }

    void
    DVFSHandler::serialize(CheckpointOut &cp) const
    {
        SERIALIZE_SCALAR(enableHandler);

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
            warn("DVFS: Forcing enable handler status to unserialized value of %d", enableHandler);
        }

        std::vector<DomainID> domain_ids;
        std::vector<PerfLevel> perf_levels;
        std::vector<Tick> whens;
        UNSERIALIZE_CONTAINER(domain_ids);
        UNSERIALIZE_CONTAINER(perf_levels);
        UNSERIALIZE_CONTAINER(whens);

        for (size_t i = 0; i < domain_ids.size(); ++i)
        {
            UpdateEvent *event = &updatePerfLevelEvents[domain_ids[i]];

            event->domainIDToSet = domain_ids[i];
            event->perfLevelToSet = perf_levels[i];

            if (whens[i])
                schedule(event, whens[i]);
        }
        UpdateEvent::dvfsHandler = this;
    }

} // namespace gem5
