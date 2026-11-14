/* Quarry: shared world, items, and the heap-sized game record.
   Positions are 8.8 fixed point (256 units = one block). Yaw is 0..255. */
#ifndef QUARRY_GAME_H
#define QUARRY_GAME_H

/* The 68000 image is freestanding. These match the routines in support.c. */
void *memcpy(void *, const void *, unsigned long);
void *memset(void *, int, unsigned long);
void *memmove(void *, const void *, unsigned long);

#define WX 48
#define WY 32
#define WZ 48
#define NBLOCKS ((WX * WY * WZ) / 2)
#define SAVE_BYTES (64 + NBLOCKS)
#define MAX_FACES 300

#define AIR 0
#define GRASS 1
#define DIRT 2
#define STONE 3
#define LOG 4
#define LEAVES 5
#define PLANKS 6
#define COBBLE 7
#define SAND 8
#define WATER 9
#define COAL 10
#define BEDROCK 11
#define MALLET 12
#define PICK 13
#define STICKS 14

#define VIEW_TOP 20
#define VIEW_BOT 299
#define CX 256
#define CY 160

#define SLOT0_X 128
#define SLOT_PITCH 32
#define SLOT_Y 306
#define SLOT_SIZE 28

#define PANEL_X 146
#define PANEL_Y 44
#define PANEL_W 220
#define PANEL_H 176
#define GRID_X 168
#define GRID_Y 78
#define GRID_P 40
#define GRID_S 32
#define OUT_X 292
#define OUT_Y 98

typedef struct {
  /* A face cut by the near plane can have five corners. */
  short x[5];
  short y[5];
  short dist;
  unsigned char n;
  unsigned char pat;
} Face;

typedef struct {
  unsigned char blocks[NBLOCKS];
  Face faces[MAX_FACES];
  short span_l[342];
  short span_r[342];
  short px, py, pz;
  short vy;
  short yaw;
  short pitch;
  unsigned char hot_id[8];
  unsigned char hot_n[8];
  unsigned char slot;
  unsigned char hp;
  unsigned char on_ground;
  unsigned char craft_on;
  unsigned char craft[4];
  unsigned short break_ticks;
  short brk_x, brk_y, brk_z;
  short aim_x, aim_y, aim_z;
  short prev_x, prev_y, prev_z;
  unsigned char aim_hit;
  short mob_x, mob_y, mob_z;
  short mob_yaw;
  unsigned char mob_hp;
  unsigned short mob_dead;
  unsigned char hurt;
  unsigned char punch;
  unsigned char beep;
  unsigned char dark;
  unsigned char sky;
  unsigned short time;
  unsigned short nfaces;
  short spawn_x, spawn_y, spawn_z, spawn_yaw;
} Game;

typedef struct {
  signed char move_x; /* strafe, -1..1 */
  signed char move_z; /* forward, -1..1 */
  unsigned char jump;
  unsigned char dig;
  unsigned char place;
  unsigned char craft;
  unsigned char select; /* 1..8, or 0 */
  unsigned char click;
  short look_x, look_y;
  short click_x, click_y;
} Input;

static inline int cell(const Game *g, int x, int y, int z) {
  int i;
  unsigned char b;
  if ((unsigned)x >= WX || (unsigned)y >= WY || (unsigned)z >= WZ) return BEDROCK;
  i = (y * WZ + z) * WX + x;
  b = g->blocks[i >> 1];
  return (i & 1) ? (b & 15) : (b >> 4);
}

static inline void cell_set(Game *g, int x, int y, int z, int v) {
  int i;
  unsigned char *p;
  if ((unsigned)x >= WX || (unsigned)y >= WY || (unsigned)z >= WZ) return;
  i = (y * WZ + z) * WX + x;
  p = &g->blocks[i >> 1];
  v &= 15;
  if (i & 1) *p = (unsigned char)((*p & 0xF0) | v);
  else *p = (unsigned char)((*p & 0x0F) | (v << 4));
}

int isin(int a);
int icos(int a);
void world_generate(Game *g);
int save_export(const Game *g, unsigned char *dst);
int save_import(Game *g, const unsigned char *src, int n);
int look_ray(const Game *g, int *hx, int *hy, int *hz, int *px, int *py, int *pz);

void frame_look(Game *g, const Input *in);
void game_tick(Game *g, const Input *in);
int craft_preview(const Game *g, int *id, int *n);
void craft_put(Game *g, int grid);
void craft_take(Game *g);

void game_draw(Game *g, unsigned char *fb, int stride);

#endif
