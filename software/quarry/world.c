#include "game.h"

/* sin(a/256 * tau) in 8.8. 256 means 1.0. cos(a) is sin(a+64). */
static const short sintab[256] = {
  0,6,13,19,25,31,38,44,50,56,62,68,74,80,86,92,
  98,104,109,115,121,126,132,137,142,147,152,157,162,167,172,177,
  181,185,190,194,198,202,206,209,213,216,220,223,226,229,231,234,
  237,239,241,243,245,247,248,250,251,252,253,254,255,255,256,256,
  256,256,256,255,255,254,253,252,251,250,248,247,245,243,241,239,
  237,234,231,229,226,223,220,216,213,209,206,202,198,194,190,185,
  181,177,172,167,162,157,152,147,142,137,132,126,121,115,109,104,
  98,92,86,80,74,68,62,56,50,44,38,31,25,19,13,6,
  0,-6,-13,-19,-25,-31,-38,-44,-50,-56,-62,-68,-74,-80,-86,-92,
  -98,-104,-109,-115,-121,-126,-132,-137,-142,-147,-152,-157,-162,-167,-172,-177,
  -181,-185,-190,-194,-198,-202,-206,-209,-213,-216,-220,-223,-226,-229,-231,-234,
  -237,-239,-241,-243,-245,-247,-248,-250,-251,-252,-253,-254,-255,-255,-256,-256,
  -256,-256,-256,-255,-255,-254,-253,-252,-251,-250,-248,-247,-245,-243,-241,-239,
  -237,-234,-231,-229,-226,-223,-220,-216,-213,-209,-206,-202,-198,-194,-190,-185,
  -181,-177,-172,-167,-162,-157,-152,-147,-142,-137,-132,-126,-121,-115,-109,-104,
  -98,-92,-86,-80,-74,-68,-62,-56,-50,-44,-38,-31,-25,-19,-13,-6
};

int isin(int a) { return sintab[a & 255]; }
int icos(int a) { return sintab[(a + 64) & 255]; }

static unsigned short mix16(unsigned x, unsigned z) {
  /* 16-bit hash uses the 68000 hardware MULU.W instruction so world generation
     completes in ~1 second instead of a minute of software 32-bit divides. */
  unsigned short n = (unsigned short)(x * 40503u + z * 25183u + 12347u);
  n = (unsigned short)((n ^ (n >> 7)) * 49999u);
  return (unsigned short)(n ^ (n >> 9));
}

static int surface_y(const Game *g, int x, int z) {
  int y;
  for (y = WY - 2; y > 1; y--)
    if (cell(g, x, y, z) != AIR && cell(g, x, y + 1, z) == AIR) return y;
  return 8;
}

/* Ground under trees and the cobble pile. surface_y would stand on the canopy. */
static int ground_y(const Game *g, int x, int z) {
  int y;
  for (y = WY - 2; y > 1; y--) {
    int id = cell(g, x, y, z);
    if (id == AIR || id == LOG || id == LEAVES || id == COBBLE) continue;
    return y;
  }
  return 8;
}

static void spawn_at(Game *g, int x, int z, int yaw) {
  int dx, dz, yy, y;
  /* Open a pad so the eye is not inside a trunk. The camera sits in the
     middle of the cell, level, looking across the pad. */
  for (dz = -2; dz <= 2; dz++)
    for (dx = -2; dx <= 2; dx++) {
      int sx = x + dx, sz = z + dz, gy;
      if ((unsigned)sx >= WX || (unsigned)sz >= WZ) continue;
      gy = ground_y(g, sx, sz);
      for (yy = gy + 1; yy < gy + 6 && yy < WY; yy++) cell_set(g, sx, yy, sz, AIR);
    }
  y = ground_y(g, x, z);
  g->px = (short)((x << 8) + 128);
  g->py = (short)((y + 1) << 8);
  g->pz = (short)((z << 8) + 128);
  g->yaw = (short)yaw;
  g->pitch = 0;
  g->spawn_x = g->px;
  g->spawn_y = g->py;
  g->spawn_z = g->pz;
  g->spawn_yaw = (short)yaw;
  g->on_ground = 1;
}

void world_generate(Game *g) {
  int x, y, z, i, dx, dz;
  int cx, cy, cz;
  memset(g, 0, sizeof *g);
  for (z = 0; z < WZ; z++) {
    int z3 = z / 3;
    for (x = 0; x < WX; x++) {
      int dx = x - 23, dz = z - 23;
      int pond = dx * dx + dz * dz < 36;
      int h = 11 + (mix16((unsigned)(x / 3), (unsigned)z3) & 3);
      int top_y = pond ? 9 : h;
      if (pond) h = 8;
      cell_set(g, x, 0, z, BEDROCK);
      for (y = 1; y <= top_y; y++) {
        int id = AIR;
        if (y < h - 3) {
          id = (mix16((unsigned)(x * 3 + y), (unsigned)z) % 13u == 0) ? COAL : STONE;
        } else if (y < h) {
          id = pond ? SAND : DIRT;
        } else if (y == h && !pond) {
          id = GRASS;
        } else if (pond && y <= 9) {
          id = WATER;
        }
        if (id != AIR) cell_set(g, x, y, z, id);
      }
      if (!pond && (mix16((unsigned)x, (unsigned)z) % 19u) == 1) {
        int top = h;
        for (y = 1; y <= 3; y++) cell_set(g, x, top + y, z, LOG);
        for (dz = -1; dz <= 1; dz++)
          for (dx = -1; dx <= 1; dx++)
            for (y = 2; y <= 4; y++) {
              int lx = x + dx, ly = top + y, lz = z + dz;
              if ((unsigned)lx >= WX || (unsigned)ly >= WY || (unsigned)lz >= WZ) continue;
              if (dx == 0 && dz == 0 && y < 4) continue;
              if (cell(g, lx, ly, lz) == AIR) cell_set(g, lx, ly, lz, LEAVES);
            }
      }
    }
  }
  /* A cobble outcrop. Fists can break cobble; stone waits for a pick. */
  for (dz = 0; dz < 2; dz++)
    for (dx = 0; dx < 2; dx++) {
      int x0 = 20 + dx, z0 = 34 + dz;
      int h = surface_y(g, x0, z0);
      cell_set(g, x0, h + 1, z0, COBBLE);
      if (dx == 0 && dz == 0) cell_set(g, x0, h + 2, z0, COBBLE);
    }
  cx = 8; cy = 4; cz = 10;
  for (i = 0; i < 80; i++) {
    int k;
    cx += (int)(mix16((unsigned)i, 1) % 3u) - 1;
    cy += (int)(mix16((unsigned)i, 2) % 3u) - 1;
    cz += (int)(mix16((unsigned)i, 3) % 3u) - 1;
    if (cx < 2) cx = 2;
    if (cz < 2) cz = 2;
    if (cx > WX - 3) cx = WX - 3;
    if (cz > WZ - 3) cz = WZ - 3;
    if (cy < 2) cy = 2;
    if (cy > 8) cy = 8;
    for (k = 0; k < 8; k++) {
      int x0 = cx + (k & 1), y0 = cy + ((k >> 1) & 1), z0 = cz + (k >> 2);
      if (cell(g, x0, y0, z0) != BEDROCK) cell_set(g, x0, y0, z0, AIR);
    }
  }
  spawn_at(g, 8, 8, 32);
  {
    int mx = 32, mz = 14;
    int my = surface_y(g, mx, mz);
    g->mob_x = (short)(mx << 8);
    g->mob_y = (short)((my + 1) << 8);
    g->mob_z = (short)(mz << 8);
    g->mob_yaw = 128;
    g->mob_hp = 5;
  }
  g->hp = 10;
  g->sky = 0;
}

static void wr_short(unsigned char *p, int o, int v) {
  p[o] = (unsigned char)((v >> 8) & 255);
  p[o + 1] = (unsigned char)(v & 255);
}
static int rd_short(const unsigned char *p, int o) {
  return (short)((p[o] << 8) | p[o + 1]);
}
static int rd_u16(const unsigned char *p, int o) {
  return (p[o] << 8) | p[o + 1];
}

int save_export(const Game *g, unsigned char *d) {
  unsigned sum = 0;
  int i;
  memset(d, 0, SAVE_BYTES);
  d[0] = 'Q'; d[1] = 'R'; d[2] = 'Y'; d[3] = '1';
  wr_short(d, 4, 1);
  wr_short(d, 6, g->px); wr_short(d, 8, g->py); wr_short(d, 10, g->pz);
  wr_short(d, 12, g->yaw); wr_short(d, 14, g->pitch);
  d[16] = g->hp; d[17] = g->slot; d[18] = g->on_ground; d[19] = g->mob_hp;
  wr_short(d, 20, g->time);
  wr_short(d, 22, g->mob_x); wr_short(d, 24, g->mob_y); wr_short(d, 26, g->mob_z);
  wr_short(d, 28, g->mob_yaw);
  memcpy(d + 30, g->hot_id, 8);
  memcpy(d + 38, g->hot_n, 8);
  memcpy(d + 46, g->craft, 4);
  d[50] = g->craft_on;
  wr_short(d, 54, g->spawn_x); wr_short(d, 56, g->spawn_y); wr_short(d, 58, g->spawn_z);
  wr_short(d, 60, g->spawn_yaw);
  memcpy(d + 64, g->blocks, NBLOCKS);
  for (i = 64; i < SAVE_BYTES; i++) sum = (sum + d[i]) & 0xFFFF;
  wr_short(d, 52, (int)sum);
  return SAVE_BYTES;
}

int save_import(Game *g, const unsigned char *d, int n) {
  /* Validate first, then write straight into g. A local Game copy would be
     about 45 KB of stack; the 512K Mac gives an application about 8 KB, so the
     copy ran over the heap (the game record itself) and crashed with ID 2. */
  unsigned sum = 0;
  int i;
  if (n < SAVE_BYTES) return -1;
  if (d[0] != 'Q' || d[1] != 'R' || d[2] != 'Y' || d[3] != '1') return -1;
  if (rd_u16(d, 4) != 1) return -1;
  for (i = 64; i < SAVE_BYTES; i++) sum = (sum + d[i]) & 0xFFFF;
  if (rd_u16(d, 52) != (int)sum) return -1;
  memset(g, 0, sizeof *g);
  memcpy(g->blocks, d + 64, NBLOCKS);
  g->px = (short)rd_short(d, 6); g->py = (short)rd_short(d, 8); g->pz = (short)rd_short(d, 10);
  g->yaw = (short)rd_short(d, 12); g->pitch = (short)rd_short(d, 14);
  g->hp = d[16] ? d[16] : 10;
  g->slot = d[17] < 8 ? d[17] : 0;
  g->on_ground = d[18];
  g->mob_hp = d[19];
  g->time = (unsigned short)rd_short(d, 20);
  g->mob_x = (short)rd_short(d, 22); g->mob_y = (short)rd_short(d, 24); g->mob_z = (short)rd_short(d, 26);
  g->mob_yaw = (short)rd_short(d, 28);
  memcpy(g->hot_id, d + 30, 8);
  memcpy(g->hot_n, d + 38, 8);
  memcpy(g->craft, d + 46, 4);
  g->craft_on = d[50];
  g->spawn_x = (short)rd_short(d, 54); g->spawn_y = (short)rd_short(d, 56);
  g->spawn_z = (short)rd_short(d, 58); g->spawn_yaw = (short)rd_short(d, 60);
  if (g->pitch > 28) g->pitch = 28;
  if (g->pitch < -28) g->pitch = -28;
  return 0;
}

/* Step a short ray from the eye. Returns 1 and the solid cell, plus the air
   cell just before it (where a placed block goes). */
int look_ray(const Game *g, int *hx, int *hy, int *hz, int *px, int *py, int *pz) {
  int s = isin(g->yaw), c = icos(g->yaw);
  int sp = isin(g->pitch), cp = icos(g->pitch);
  int fx = (s * cp) >> 8;
  int fz = (c * cp) >> 8;
  int fy = sp;
  int x = g->px, y = g->py + 384, z = g->pz;
  int lx = -999, ly = 0, lz = 0;
  int i;
  for (i = 0; i < 36; i++) {
    int bx = x >> 8, by = y >> 8, bz = z >> 8;
    if (cell(g, bx, by, bz) != AIR) {
      *hx = bx; *hy = by; *hz = bz;
      *px = lx; *py = ly; *pz = lz;
      return 1;
    }
    lx = bx; ly = by; lz = bz;
    x += (fx * 48) >> 8;
    y += (fy * 48) >> 8;
    z += (fz * 48) >> 8;
  }
  return 0;
}
