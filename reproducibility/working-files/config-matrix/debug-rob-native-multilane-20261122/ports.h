#pragma once
#include "bridges/peek_poke.h"
inline peek_poke_t::PortMap fixture_inputs(){return {{"reset",{20,1}},{"response_1",{24,25}},{"response_3",{124,25}},{"response_5",{224,25}}};}
inline peek_poke_t::PortMap fixture_outputs(){return {{"request_0",{324,28}},{"request_1",{436,2}},{"request_2",{444,28}},{"request_3",{556,2}},{"request_4",{564,28}},{"request_5",{676,2}},{"request_6",{684,20}},{"request_7",{764,20}},{"request_8",{844,20}},{"request_9",{924,20}},{"request_10",{1004,20}},{"request_11",{1084,20}},{"captured_1",{1164,25}},{"captured_3",{1264,25}},{"captured_5",{1364,25}}};}
constexpr unsigned preciseAddress=1464;
