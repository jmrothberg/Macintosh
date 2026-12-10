// SPDX-License-Identifier: GPL-2.0-only
#pragma once
#include <stdint.h>

namespace touch_keyboard {
constexpr int top=182, rowHeight=40, rows=4;
enum : uint8_t { modeKey=128, doneKey, shift=0x38, command=0x37, option=0x3a };

struct Key { uint8_t code; const char *normal, *shifted; };
struct Row { const Key *keys; int count; };

constexpr Key letters[][10]={
    {{0x0c,"q","Q"},{0x0d,"w","W"},{0x0e,"e","E"},{0x0f,"r","R"},{0x11,"t","T"},
     {0x10,"y","Y"},{0x20,"u","U"},{0x22,"i","I"},{0x1f,"o","O"},{0x23,"p","P"}},
    {{0x00,"a","A"},{0x01,"s","S"},{0x02,"d","D"},{0x03,"f","F"},{0x05,"g","G"},
     {0x04,"h","H"},{0x26,"j","J"},{0x28,"k","K"},{0x25,"l","L"},{0x27,"'","\""}},
    {{shift,"Shift"},{0x06,"z","Z"},{0x07,"x","X"},{0x08,"c","C"},{0x09,"v","V"},
     {0x0b,"b","B"},{0x2d,"n","N"},{0x2e,"m","M"},{0x2f,".",">"},{0x33,"Delete"}}
};
constexpr Key symbols[][10]={
    {{0x12,"1","!"},{0x13,"2","@"},{0x14,"3","#"},{0x15,"4","$"},{0x17,"5","%"},
     {0x16,"6","^"},{0x1a,"7","&"},{0x1c,"8","*"},{0x19,"9","("},{0x1d,"0",")"}},
    {{0x1b,"-","_"},{0x18,"=","+"},{0x21,"[","{"},{0x1e,"]","}"},{0x2a,"\\","|"},
     {0x29,";",":"},{0x27,"'","\""},{0x2b,",","<"},{0x2f,".",">"},{0x2c,"/","?"}},
    {{shift,"Shift"},{0x32,"`","~"},{0x35,"Esc"},{0x7b,"Left"},{0x7c,"Right"},
     {0x7e,"Up"},{0x7d,"Down"},{0x33,"Delete"}}
};
constexpr Key bottom[]={{modeKey,"123"},{command,"Cmd"},{option,"Opt"},{0x30,"Tab"},
                        {0x31,"Space"},{0x24,"Return"},{doneKey,"Done"}};

inline Row row(int index,bool numbers) {
    if (index==3) return {bottom,7};
    return {numbers ? symbols[index] : letters[index], numbers && index==2 ? 8 : 10};
}
}
