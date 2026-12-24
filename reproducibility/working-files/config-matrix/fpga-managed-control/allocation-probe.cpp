#include "goldengate/ControlAddressDecode.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/FormatVariadic.h"
#include "llvm/Support/raw_ostream.h"
#include <deque>
#include <fstream>
#include <string>
int main(int argc,char **argv) {
  if(argc!=4)return 2;
  std::deque<std::string> names;
  llvm::SmallVector<goldengate::ControlMMIOWidget> widgets;
  std::string name;unsigned words;
  std::ifstream banks(argv[2]);
  if(!banks)return 3;
  while(banks>>name>>words){names.push_back(name);widgets.push_back({names.back(),words});}
  std::ifstream sources(argv[3]);if(!sources)return 4;
  unsigned n=0;while(sources>>name>>words)++n;
  if(n)widgets.push_back({"FPGAManagedStreamEngine_0",7*n});
  llvm::SmallVector<goldengate::ControlMMIORegion> regions{{"sentinel",7,9}};
  std::string error;bool accepted=mlir::succeeded(goldengate::allocateControlMMIORegions(std::stoul(argv[1]),widgets,regions,error));
  if(!accepted&&(regions.size()!=1||regions[0].name!="sentinel"||regions[0].start!=7||regions[0].size!=9))return 5;
  llvm::json::Array rows;if(accepted)for(auto r:regions)rows.push_back(llvm::json::Object{{"name",r.name},{"start",r.start},{"size",r.size}});
  llvm::outs()<<llvm::formatv("{0:2}",llvm::json::Value(llvm::json::Object{{"accepted",accepted},{"regions",std::move(rows)},{"diagnostic",error},{"atomicRejection",!accepted}}))<<'\n';
  return 0;
}
