
#ifdef GET_INCLUDES
#include "bridges/fased_memory_timing_model.h"
#endif // GET_INCLUDES
#ifdef GET_BRIDGE_CONSTRUCTOR
registry.add_widget(new FASEDMemoryTimingModel(
  simif,
  AddressMap{
    std::vector<std::pair<std::string, uint32_t>>{
      { std::string("writeLatency"), 128U },
      { std::string("readLatency"), 132U },
      { std::string("writeMaxReqs"), 136U },
      { std::string("readMaxReqs"), 140U },
      { std::string("writeOutstandingHistogram_0"), 144U },
      { std::string("writeOutstandingHistogram_1"), 148U },
      { std::string("writeOutstandingHistogram_2"), 152U },
      { std::string("writeOutstandingHistogram_3"), 156U },
      { std::string("writeOutstandingHistogram_4"), 160U },
      { std::string("readOutstandingHistogram_0"), 164U },
      { std::string("readOutstandingHistogram_1"), 168U },
      { std::string("readOutstandingHistogram_2"), 172U },
      { std::string("readOutstandingHistogram_3"), 176U },
      { std::string("readOutstandingHistogram_4"), 180U },
      { std::string("totalWriteBeats"), 184U },
      { std::string("totalReadBeats"), 188U },
      { std::string("totalWrites"), 192U },
      { std::string("totalReads"), 196U },
      { std::string("relaxFunctionalModel"), 200U },
      { std::string("rrespError"), 204U },
      { std::string("brespError"), 208U },
    },
    std::vector<std::pair<std::string, uint32_t>>{
      { std::string("writeLatency"), 128U },
      { std::string("readLatency"), 132U },
      { std::string("writeMaxReqs"), 136U },
      { std::string("readMaxReqs"), 140U },
      { std::string("relaxFunctionalModel"), 200U },
    }
  },
  0,
  args,
  std::string("memory_stats0.csv"),
  1L << 35U
));
#endif // GET_BRIDGE_CONSTRUCTOR
