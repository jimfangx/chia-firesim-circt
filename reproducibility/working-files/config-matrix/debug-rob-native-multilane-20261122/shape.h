#pragma once
#include <vector>
constexpr unsigned endpointCount=12,pushMask=4053,popMask=42,gatedWB=6,stimulusWidth=6380;
static const std::vector<unsigned> requestWidths={873,33,873,33,873,33,610,610,610,610,610,610};
static const std::vector<unsigned> requestOffsets={0,873,906,1779,1812,2685,2718,3328,3938,4548,5158,5768};
static const std::vector<unsigned> popIndices={1,3,5};
