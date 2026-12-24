#pragma once
#include <vector>
constexpr unsigned endpointCount=5,pushMask=23,popMask=8,gatedWB=0,stimulusWidth=2738;
static const std::vector<unsigned> requestWidths={610,610,873,33,610};
static const std::vector<unsigned> requestOffsets={0,610,1220,2093,2126};
static const std::vector<unsigned> popIndices={3};
