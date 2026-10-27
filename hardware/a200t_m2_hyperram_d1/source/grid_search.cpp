// Four-layer conservative grid search. Geometry and final acceptance remain in KiCad.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <queue>
#include <vector>
struct Entry { float score,cost; uint32_t id; bool operator<(const Entry& b)const{return score>b.score;} };
int main(int argc,char**argv){
 if(argc!=4)return 2;
 std::ifstream in(argv[1],std::ios::binary);std::array<int32_t,5> h{};in.read((char*)h.data(),sizeof(h));
 int W=h[0],H=h[1],ns=h[2],nt=h[3],layers=h[4];
 if(W<2||H<2||W>10000||H>10000||ns<1||nt<1||layers<1||layers>8)return 3;
 std::vector<std::array<int32_t,3>> starts(ns),targets(nt);in.read((char*)starts.data(),ns*12);in.read((char*)targets.data(),nt*12);
 uint32_t area=uint32_t(W)*H,total=area*layers;std::vector<uint8_t> g(area*(layers+1));in.read((char*)g.data(),g.size());if(!in)return 4;
 int xmin=W,xmax=0,ymin=H,ymax=0;for(auto a:targets){xmin=std::min(xmin,a[0]);xmax=std::max(xmax,a[0]);ymin=std::min(ymin,a[1]);ymax=std::max(ymax,a[1]);}
 float weight=std::stof(argv[3]);auto heuristic=[&](int x,int y){int dx=std::max({xmin-x,0,x-xmax}),dy=std::max({ymin-y,0,y-ymax});return float(std::max(dx,dy)+.41421356237*std::min(dx,dy));};
 auto index=[&](int x,int y,int k){return uint32_t(k)*area+uint32_t(y)*W+x;};
 std::vector<uint8_t> goal(total,0);for(auto a:targets)goal[index(a[0],a[1],a[2])]=1;
 std::vector<float> dist(total,std::numeric_limits<float>::infinity());std::vector<uint32_t> parent(total,UINT32_MAX);std::priority_queue<Entry> heap;
 for(auto q:starts){auto a=index(q[0],q[1],q[2]);if(!g[a]){dist[a]=0;heap.push({weight*heuristic(q[0],q[1]),0,a});}}
 const int dx[8]={1,-1,0,0,1,1,-1,-1},dy[8]={0,0,1,-1,1,-1,1,-1};
 uint32_t finish=UINT32_MAX;uint64_t expanded=0;
 std::array<int,8> loX,loY,hiX,hiY;loX.fill(W);loY.fill(H);hiX.fill(-1);hiY.fill(-1);
 while(!heap.empty()){
  Entry q=heap.top();heap.pop();if(q.cost!=dist[q.id])continue;
  int k=q.id/area,y=(q.id%area)/W,x=q.id%W;
  loX[k]=std::min(loX[k],x);loY[k]=std::min(loY[k],y);hiX[k]=std::max(hiX[k],x);hiY[k]=std::max(hiY[k],y);
  if(goal[q.id]){finish=q.id;break;}
  if(++expanded>std::max(uint64_t(20000000),uint64_t(area)*6))break;
  auto update=[&](uint32_t id,float extra,int xx,int yy){float nc=q.cost+extra;if(nc<dist[id]){dist[id]=nc;parent[id]=q.id;heap.push({nc+weight*heuristic(xx,yy),nc,id});}};
  for(int d=0;d<8;d++){
   int xx=x+dx[d],yy=y+dy[d];if(xx<1||yy<1||xx>=W-1||yy>=H-1)continue;
   auto n=index(xx,yy,k);if(g[n])continue;
   if(d>=4&&(g[index(xx,y,k)]||g[index(x,yy,k)]))continue;
   update(n,(d>=4?1.41421356237f:1.0f)*(k>=4?1.2f:1.0f),xx,yy);
  }
  if(!g[layers*area+y*W+x])for(int kk=0;kk<layers;kk++)if(kk!=k&&!g[index(x,y,kk)])update(index(x,y,kk),80,x,y);
 }
 std::ofstream out(argv[2]);out<<"{\"expanded\":"<<expanded<<",\"visited_bounds\":[";
 for(int k=0;k<layers;k++){if(k)out<<",";out<<"["<<loX[k]<<","<<loY[k]<<","<<hiX[k]<<","<<hiY[k]<<"]";}out<<"],\"path\":[";
 if(finish!=UINT32_MAX){std::vector<uint32_t> path;for(auto n=finish;n!=UINT32_MAX;n=parent[n])path.push_back(n);std::reverse(path.begin(),path.end());
  for(size_t i=0;i<path.size();i++){auto n=path[i];if(i)out<<",";out<<"["<<n%W<<","<<(n%area)/W<<","<<n/area<<"]";}
 }
 out<<"]}";return finish==UINT32_MAX?5:0;
}
