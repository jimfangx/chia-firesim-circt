// See LICENSE for license details.
#pragma once
#include "circt/Dialect/FIRRTL/FIRRTLOps.h"
#include "llvm/Support/MathExtras.h"
#include <algorithm>
#include <cstdint>
#include <string>

namespace goldengate {
// Production assembly records whether a retained bridge requests host DRAM.
// Focused historical fixtures without this selection retain their old behavior.
inline mlir::LogicalResult getHostMemoryEnabled(
    circt::firrtl::CircuitOp circuit, bool &enabled, std::string &error) {
  auto raw=circuit->getAttr("goldengate.hostMemoryEnabled");
  auto value=mlir::dyn_cast_or_null<mlir::BoolAttr>(raw);
  if(raw&&!value) {
    error="host memory selection must be Boolean";return mlir::failure();
  }
  enabled=!value||value.getValue();
  if(!enabled) {
    if(auto annotations=circuit->getAttrOfType<mlir::ArrayAttr>("rawAnnotations"))
      for(auto a:annotations)if(auto row=mlir::dyn_cast<mlir::DictionaryAttr>(a))
        if(auto widget=row.getAs<mlir::StringAttr>("widgetClass");
            widget&&widget.getValue()=="midas.models.FASEDMemoryTimingModel") {
          error="disabled host memory conflicts with a retained FASED constructor";return mlir::failure();
        }
    for(auto m:circuit.getOps<circt::firrtl::FModuleLike>())
      if(m.getModuleName().starts_with("GGFASED")||m.getModuleName().starts_with("GGLoadMem")) {
        error="disabled host memory has orphan FASED or LoadMem hardware";return mlir::failure();
      }
  }
  return mlir::success();
}
// The aggregate host path uses split 32-bit LoadMem address registers.
// Hosts of at most32 address bits have a zero-width high-address register.
inline mlir::LogicalResult getHostMemoryAddressBits(
    circt::firrtl::CircuitOp circuit, unsigned &bits, std::string &error) {
  auto raw=circuit->getAttr("goldengate.hostMemoryAddressBits");
  auto value=mlir::dyn_cast_or_null<mlir::IntegerAttr>(raw);
  if(raw&&(!value||value.getValue().getBitWidth()>64||value.getInt()<30||value.getInt()>62)) {
    error="host memory requires an integer address width from 30 through 62";
    return mlir::failure();
  }
  bits=value?unsigned(value.getInt()):34;
  return mlir::success();
}

inline unsigned getHostMemoryHighAddressBits(unsigned bits) {
  return bits > 32 ? bits - 32 : 0;
}
inline unsigned getHostMemoryLowAddressBits(unsigned bits) {
  return std::min(32u, bits);
}

// Internal masters address the connected channel span; physical memory ports
// address individual channels. Unused physical ports remain in the shell ABI.
struct HostMemoryPlatformGeometry {
  unsigned channels = 1, connectedChannels = 1, addressBits = 34, idBits = 16;
};
inline circt::firrtl::BundleType getHostMemoryChannelType(
    mlir::MLIRContext *ctx, const HostMemoryPlatformGeometry &geometry) {
  using namespace circt::firrtl;
  using Field=std::pair<llvm::StringRef,unsigned>;
  auto token=[&](llvm::ArrayRef<Field> fields) {
    llvm::SmallVector<BundleType::BundleElement> bits;
    for(auto [name,width]:fields)
      bits.push_back({mlir::StringAttr::get(ctx,name),false,UIntType::get(ctx,width)});
    return BundleType::get(ctx,{
      {mlir::StringAttr::get(ctx,"ready"),true,UIntType::get(ctx,1)},
      {mlir::StringAttr::get(ctx,"valid"),false,UIntType::get(ctx,1)},
      {mlir::StringAttr::get(ctx,"bits"),false,BundleType::get(ctx,bits)}});
  };
  auto address=token({{"id",geometry.idBits},{"addr",geometry.addressBits},
      {"len",8},{"size",3},{"burst",2},{"lock",1},{"cache",4},{"prot",3},{"qos",4}});
  return BundleType::get(ctx,{
    {mlir::StringAttr::get(ctx,"aw"),false,address},
    {mlir::StringAttr::get(ctx,"w"),false,token({{"data",64},{"strb",8},{"last",1}})},
    {mlir::StringAttr::get(ctx,"b"),true,token({{"id",geometry.idBits},{"resp",2}})},
    {mlir::StringAttr::get(ctx,"ar"),false,address},
    {mlir::StringAttr::get(ctx,"r"),true,token({{"id",geometry.idBits},{"data",64},{"resp",2},{"last",1}})}});
}
inline mlir::LogicalResult getHostMemoryPlatformGeometry(
    circt::firrtl::CircuitOp circuit, HostMemoryPlatformGeometry &geometry,
    std::string &error) {
  using namespace mlir;
  unsigned hostBits;
  if(failed(getHostMemoryAddressBits(circuit,hostBits,error)))return failure();
  HostMemoryPlatformGeometry result;result.addressBits=hostBits;
  bool enabled;
  if(failed(getHostMemoryEnabled(circuit,enabled,error)))return failure();
  auto read=[&](StringRef name,unsigned &out,unsigned min,unsigned max) {
    auto raw=circuit->getAttr(name);auto value=dyn_cast_or_null<IntegerAttr>(raw);
    if(raw&&(!value||isa<BoolAttr>(raw)||value.getValue().getBitWidth()>64||value.getInt()<min||value.getInt()>max))return false;
    if(value)out=value.getInt();return true;
  };
  if(!read("goldengate.hostMemoryChannels",result.channels,1,4)||
      !llvm::isPowerOf2_32(result.channels)) {
    error="physical host memory requires one, two or four channels";return failure();
  }
  result.connectedChannels=enabled?result.channels:0;
  if(!read("goldengate.hostMemoryConnectedChannels",result.connectedChannels,enabled?1:0,enabled?result.channels:0)||
      !read("goldengate.hostMemoryChannelAddressBits",result.addressBits,1,62)||
      !read("goldengate.hostMemoryIDBits",result.idBits,1,32)||
      result.addressBits+(enabled?llvm::Log2_64_Ceil(result.connectedChannels):0)!=hostBits) {
    error="physical host memory geometry must match the negotiated connected-channel address span";return failure();
  }
  geometry=result;return success();
}

// FPGATop allocates a virtual region's full span (including holes), rounded to
// a 4 KiB page. LoadMem receives that total, not the physical channel capacity.
// Standalone legacy LoadMem fixtures without a FASED constructor model the
// original full-channel allocation. Multiple memory regions remain unsupported.
inline mlir::LogicalResult getLoadMemZeroFillBytes(
    circt::firrtl::CircuitOp circuit, unsigned hostBits,
    uint64_t &bytes, std::string &error) {
  using namespace mlir;
  DictionaryAttr key;
  for(auto m:circuit.getOps<circt::firrtl::FModuleOp>())
    if(m.getName()=="GGFASEDTokenEngine")key=m->getAttrOfType<DictionaryAttr>("goldengate.bridgeConstructor");
  if(!key)if(auto raw=circuit->getAttrOfType<ArrayAttr>("rawAnnotations"))
    for(auto a:raw)if(auto row=dyn_cast<DictionaryAttr>(a))
      if(auto widget=row.getAs<StringAttr>("widgetClass");
          widget&&widget.getValue()=="midas.models.FASEDMemoryTimingModel") {
        if(key){error="LoadMem requires one supported FASED region allocation";return failure();}
        key=row.getAs<DictionaryAttr>("widgetConstructorKey");
        if(!key){error="LoadMem FASED allocation lacks constructor metadata";return failure();}
      }
  const uint64_t capacity=uint64_t(1)<<hostBits;
  if(!key){bytes=capacity;return success();}
  auto region=key.getAs<StringAttr>("memoryRegionName");
  auto widths=key.getAs<DictionaryAttr>("axi4Widths");
  auto width=widths?widths.getAs<IntegerAttr>("addrBits"):IntegerAttr();
  auto edge=key.getAs<DictionaryAttr>("axi4Edge");
  auto addresses=edge?edge.getAs<ArrayAttr>("address"):ArrayAttr();
  if(!region||region.getValue()!="MainMemory_0"||!width||width.getValue().getBitWidth()>64||
      width.getInt()<1||width.getInt()>62||!addresses||addresses.empty()) {
    error="LoadMem requires a bounded MainMemory_0 allocation";return failure();
  }
  uint64_t base=UINT64_MAX,bound=0,limit=(uint64_t(1)<<width.getInt())-1;
  for(auto a:addresses) {
    auto row=dyn_cast<DictionaryAttr>(a);
    auto x=row?row.getAs<IntegerAttr>("base"):IntegerAttr();
    auto y=row?row.getAs<IntegerAttr>("mask"):IntegerAttr();
    if(!x||!y||x.getValue().getBitWidth()>64||y.getValue().getBitWidth()>64||
        x.getInt()<0||y.getInt()<0||(uint64_t(x.getInt())&uint64_t(y.getInt()))||
        (uint64_t(x.getInt())|uint64_t(y.getInt()))>limit) {
      error="LoadMem requires aligned nonnegative AddressSets within the guest address width";
      return failure();
    }
    base=std::min(base,uint64_t(x.getInt()));bound=std::max(bound,uint64_t(x.getInt())|uint64_t(y.getInt()));
  }
  uint64_t allocated=((bound-base+1+4095)>>12)<<12;
  if(allocated>capacity){error="LoadMem allocation exceeds physical host memory capacity";return failure();}
  bytes=allocated;return success();
}

// Match FPGATop's allocation before constructing width-dependent helpers.
// The page-rounded virtual span, including holes, determines connected nodes.
inline mlir::LogicalResult selectHostMemoryChannels(
    circt::firrtl::CircuitOp circuit, unsigned physicalChannels,
    unsigned channelAddressBits, unsigned &connectedChannels,
    unsigned &aggregateAddressBits, std::string &error) {
  if(!physicalChannels||physicalChannels>4||!llvm::isPowerOf2_32(physicalChannels)||
      channelAddressBits<30||channelAddressBits>62||channelAddressBits+llvm::Log2_32(physicalChannels)>62) {
    error="host memory channel selection requires bounded power-of-two physical geometry";return mlir::failure();
  }
  uint64_t allocated;
  if(mlir::failed(getLoadMemZeroFillBytes(circuit,
      channelAddressBits+llvm::Log2_32(physicalChannels),allocated,error)))return mlir::failure();
  unsigned required=unsigned((allocated-1)/(uint64_t(1)<<channelAddressBits))+1;
  connectedChannels=required;aggregateAddressBits=channelAddressBits+llvm::Log2_64_Ceil(required);
  return mlir::success();
}
}
