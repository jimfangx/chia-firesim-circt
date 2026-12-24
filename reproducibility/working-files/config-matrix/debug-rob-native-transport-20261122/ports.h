#pragma once
#include "bridges/peek_poke.h"
inline peek_poke_t::PortMap fixture_inputs(){return {{"reset",{20,1}},{"response_3",{24,25}}};}
inline peek_poke_t::PortMap fixture_outputs(){return {{"request_0",{124,20}},{"request_1",{204,20}},{"request_2",{284,28}},{"request_3",{396,2}},{"request_4",{404,20}},{"captured",{484,25}}};}
constexpr unsigned preciseAddress=584;
