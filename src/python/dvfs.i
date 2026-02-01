%module dvfs

%{
#include "dvfs_handler.hh"
%}

%include "std_map.i"
%include "std_pair.i"

%template(PerfLevelMap) std::map<DVFSHandler::PerfLevel, std::pair<std::string, std::string>>;

class DVFSHandler {
public:
    enum PerfLevel { LOW, MEDIUM, HIGH };
    void setPerformanceLevels(const PerfLevelMap& levels);
    // ... rest of the class declaration ...
};
