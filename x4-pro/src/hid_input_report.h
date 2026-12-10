// SPDX-License-Identifier: GPL-2.0-only
#pragma once
#include <stdint.h>
#include <stddef.h>

// Interpret the keyboard input fields for one HID Report Reference ID.
// HOGP notifications carry the payload only (the characteristic identifies the ID).
struct HidInputReport {
    struct Axis {
        unsigned bit=0,width=0;
        int read(const uint8_t *data,bool signedValue) const {
            unsigned v=0;
            for (unsigned i=0;i<width;++i)
                v|=unsigned((data[(bit+i)/8]>>((bit+i)%8))&1)<<i;
            if (signedValue && width && (v&(1u<<(width-1)))) return int(v)-int(1u<<width);
            return int(v);
        }
    };
    Axis x,y,button;
    bool hasPointer() const { return x.width && y.width; }
    struct Field { unsigned bit, width, count, usage; bool variable; };
    Field fields[24]{};
    size_t n=0;
    unsigned bits=0;
    bool parse(const uint8_t *map,size_t len,unsigned id) {
        struct Globals {unsigned page,size,count,id;} g{},stack[8];
        unsigned depth=0,first=0;
        bool haveFirst=false;
        unsigned usages[32]{},numUsages=0;
        for (size_t p=0;p<len;) {
            uint8_t tag=map[p++];
            if (tag==0xfe) {
                if (len-p<2 || len-p-2<map[p]) return false;
                p+=2+map[p]; continue;
            }
            unsigned size=tag&3;
            if (size==3) size=4;
            if (size>len-p) return false;
            uint32_t val=0;
            for (unsigned i=0;i<size;++i) val|=uint32_t(map[p++])<<(8*i);
            switch (tag&0xfc) {
                case 0x04:g.page=val;break;
                case 0x74:g.size=val;break;
                case 0x84:g.id=val;break;
                case 0x94:g.count=val;break;
                case 0xa4:if(depth==8)return false;stack[depth++]=g;break;
                case 0xb4:if(!depth)return false;g=stack[--depth];break;
                case 0x08:if(numUsages<32)usages[numUsages++]=val; [[fallthrough]];
                case 0x18:if(!haveFirst){first=val;haveFirst=true;}break;
                case 0x80:
                    if (g.id==id) {
                        if (g.count>4096 || g.size>32 || bits+g.size*g.count>32768) return false;
                        if (!(val&1) && g.page==7 && g.size && g.count) {
                            if(n==24)return false;
                            fields[n++]={bits,g.size,g.count,first,bool(val&2)};
                        }
                        if (!(val&1) && (val&2) && g.size && g.size<=16) {
                            for (unsigned i=0;i<g.count;++i) {
                                unsigned usage=i<numUsages?usages[i]:first+i;
                                Axis axis{bits+i*g.size,g.size};
                                if (g.page==1 && (val&4) && usage==0x30) x=axis;
                                if (g.page==1 && (val&4) && usage==0x31) y=axis;
                                if (g.page==9 && usage==1) button=axis;
                            }
                        }
                        bits+=g.size*g.count;
                    }
                    break;
            }
            if ((tag&12)==0) {first=0;haveFirst=false;numUsages=0;}
        }
        return n!=0 || hasPointer();
    }
    bool decode(const uint8_t *data,size_t len,uint8_t out[8]) const {
        if ((bits+7)/8>len) return false;
        unsigned used=2;
        for (size_t i=0;i<n;++i) {
            auto &f=fields[i];
            for(unsigned j=0;j<f.count;++j) {
                unsigned val=0,bit=f.bit+j*f.width;
                for(unsigned b=0;b<f.width;++b)
                    val|=uint32_t((data[(bit+b)/8]>>((bit+b)%8))&1)<<b;
                if(!val)continue;
                unsigned usage=f.variable?f.usage+j:val;
                if (usage>=224 && usage<=231) out[0]|=1u<<(usage-224);
                else if(usage && usage<=255 && used<8) out[used++]=usage;
            }
        }
        return true;
    }
};
