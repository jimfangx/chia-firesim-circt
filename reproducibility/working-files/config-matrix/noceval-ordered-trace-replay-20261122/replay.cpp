#include "source_noceval.h"
#include "noceval_endpoints.h"
#include "trace_endpoints.h"
#include "TrafficEval.h"
#include <fstream>
#include <iostream>
#include <sstream>
#include <cstdio>
#include <algorithm>
extern runtime_params_t *params;
extern traffic_eval_t *eval;
static void require(bool ok,const std::string &why){if(!ok)throw std::runtime_error(why);}
struct capture {
 std::ostringstream text;std::streambuf *previous;
 capture():previous(std::cout.rdbuf(text.rdbuf())){}
 ~capture(){std::cout.rdbuf(previous);}
};
int main(int argc,char **argv){try{
 require(argc==2,"expected original full-network trace path");uint32_t endian=1;require(*reinterpret_cast<unsigned char*>(&endian)==1,"trace format requires little-endian host");
 std::ifstream file(argv[1],std::ios::binary);require(bool(file),"original NoC trace missing");uint32_t header[2];file.read(reinterpret_cast<char*>(header),8);require(bool(file)&&header[0]==0x4e4f4345&&header[1]==1,"original trace version");
 auto endpoints=noceval_host_endpoints();require(endpoints.size()==noceval_endpoint_count,"endpoint count");
 uint64_t frames=0,events=0,wordsChecked=0,fatalResponses=0,successResponses=0;unsigned terminalEvents=0;bool resetNoSource=false;
 {
  capture output;source_noceval source(argc,argv);require(params==nullptr&&eval==nullptr,"source constructor executed original traffic callback");
  noceval_requests resetRequests;
  for(const auto &e:endpoints){resetRequests.emplace_back((e.request_width()+31)/32,0);resetRequests.back()[0]=1;}
  for(unsigned i=0;i<8;++i){auto response=source.evaluate(resetRequests);for(const auto &words:response)for(auto word:words)require(word==0,"cold original response during reset differs");require(params==nullptr&&eval==nullptr,"reset executed original source callback");}
  require(output.text.str().empty(),"reset emitted original source output");resetNoSource=true;
  while(true){
   noceval_requests requests(endpoints.size()),expected(endpoints.size());std::string expectedOutput;unsigned loaded=0;
   for(unsigned j=0;j<endpoints.size();++j){
    uint32_t record[17];file.read(reinterpret_cast<char*>(record),sizeof(record));if(file.gcount()==0){require(file.eof(),"trace read failure");break;}require(file.gcount()==sizeof(record),"truncated original callback record");
    auto cycle=uint64_t(record[0])+(uint64_t(record[1])<<32);require(cycle==frames,"original callback cycle skipped");unsigned i=noceval_callback_order[j];require(i<endpoints.size(),"callback order endpoint outside model");
    require(record[2]==unsigned(endpoints[i].kind==noceval_kind::egress)&&record[3]==trace_endpoint_ids[i],"original callback endpoint/order differs");require(record[16]<16*1024*1024,"unexpected callback stdout size");std::string text(record[16],0);file.read(text.data(),text.size());require(bool(file),"truncated original callback stdout");expectedOutput+=text;
    auto req=(endpoints[i].request_width()+31)/32,res=(endpoints[i].response_width()+31)/32;requests[i].assign(record+4,record+4+req);expected[i].assign(record+11,record+11+res);require(!(requests[i][0]&1),"nonreset trace contains reset");
    for(unsigned k=req;k<7;++k)require(record[4+k]==0,"nonzero trace request padding");for(unsigned k=res;k<5;++k)require(record[11+k]==0,"nonzero trace response padding");++loaded;
   }
   if(loaded!=endpoints.size()){terminalEvents=loaded;break;}
   auto actual=source.evaluate(requests);require(actual.size()==expected.size(),"source response count changed");
   for(unsigned i=0;i<actual.size();++i){require(actual[i].size()==expected[i].size(),"source response word count changed");for(unsigned w=0;w<actual[i].size();++w){require(actual[i][w]==expected[i][w],"original NoC response mismatch at cycle "+std::to_string(frames)+" endpoint "+std::to_string(i)+" word "+std::to_string(w));++wordsChecked;}if(endpoints[i].kind==noceval_kind::egress){fatalResponses+=(actual[i][0]&4)!=0;successResponses+=(actual[i][0]&2)!=0;}}
   require(output.text.str()==expectedOutput,"original callback stdout/statistics differ at cycle "+std::to_string(frames));output.text.str("");if(!expectedOutput.empty())std::fwrite(expectedOutput.data(),1,expectedOutput.size(),stdout);
   events+=loaded;++frames;
  }
  require(output.text.str().empty(),"final paused source horizon ran another callback");
 }
 std::printf("{\"complete_frames\":%llu,\"callback_events\":%llu,\"response_words_checked\":%llu,\"terminal_partial_events\":%u,\"fatal_responses\":%llu,\"success_responses\":%llu,\"reset_no_source_callback\":%s,\"all_response_bits_equal_original\":true,\"all_callback_stdout_equal_original\":true,\"zero_extra_final_callback\":true}\n",(unsigned long long)frames,(unsigned long long)events,(unsigned long long)wordsChecked,terminalEvents,(unsigned long long)fatalResponses,(unsigned long long)successResponses,resetNoSource?"true":"false");return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"NoCEval original-network source replay: %s\n",e.what());return 1;}}
