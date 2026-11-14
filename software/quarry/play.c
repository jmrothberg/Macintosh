#include "game.h"

void player_move(Game *g, const Input *in);

static int hot_tool(const Game *g) {
  int id;
  if (g->slot > 7 || g->hot_n[g->slot] == 0) return 0;
  id = g->hot_id[g->slot];
  if (id == MALLET || id == PICK) return id;
  return 0;
}

static int break_time(int id, int tool) {
  if (id == AIR || id == WATER || id == BEDROCK) return 0;
  if (id == STONE || id == COAL) return tool == PICK ? 22 : 0;
  if (id == COBBLE) return tool == PICK ? 16 : (tool == MALLET ? 0 : 36);
  if (id == LEAVES) return tool == MALLET ? 6 : 10;
  if (id == DIRT || id == GRASS || id == SAND) return tool == MALLET ? 8 : 18;
  if (id == LOG || id == PLANKS) return tool == MALLET ? 10 : 28;
  return 0;
}

static int drop_of(int id) {
  if (id == GRASS) return DIRT;
  if (id == STONE) return COBBLE;
  if (id == LEAVES || id == BEDROCK || id == WATER || id == AIR) return 0;
  return id;
}

static int placeable(int id) {
  return id == DIRT || id == STONE || id == LOG || id == PLANKS
      || id == COBBLE || id == SAND || id == COAL;
}

static int add_item(Game *g, int id, int n) {
  int i, left = n, have = 0, room = 0;
  if (id <= 0 || n <= 0) return 1;
  for (i = 0; i < 8; i++) if (g->hot_id[i] == id) have += g->hot_n[i];
  for (i = 0; i < 8; i++) if (g->hot_n[i] == 0) room += 64;
  for (i = 0; i < 8; i++) if (g->hot_id[i] == id && g->hot_n[i] < 64) room += 64 - g->hot_n[i];
  if (have + n > have + room) return 0;
  for (i = 0; i < 8 && left; i++) if (g->hot_id[i] == id && g->hot_n[i] < 64) {
    int m = 64 - g->hot_n[i];
    if (m > left) m = left;
    g->hot_n[i] = (unsigned char)(g->hot_n[i] + m);
    left -= m;
  }
  for (i = 0; i < 8 && left; i++) if (g->hot_n[i] == 0) {
    int m = left > 64 ? 64 : left;
    g->hot_id[i] = (unsigned char)id;
    g->hot_n[i] = (unsigned char)m;
    left -= m;
  }
  return left == 0;
}

static void take_selected(Game *g) {
  if (g->slot > 7 || g->hot_n[g->slot] == 0) return;
  g->hot_n[g->slot]--;
  if (g->hot_n[g->slot] == 0) g->hot_id[g->slot] = 0;
}

static int body_cell(const Game *g, int x, int y, int z) {
  int x0 = (g->px - 90) >> 8, x1 = (g->px + 89) >> 8;
  int z0 = (g->pz - 90) >> 8, z1 = (g->pz + 89) >> 8;
  int y0 = g->py >> 8, y1 = (g->py + 419) >> 8;
  return x >= x0 && x <= x1 && y >= y0 && y <= y1 && z >= z0 && z <= z1;
}

static void tally(const unsigned char s[4], int *count, int *total) {
  int i;
  for (i = 0; i < 16; i++) count[i] = 0;
  *total = 0;
  for (i = 0; i < 4; i++) if (s[i]) { count[s[i]]++; (*total)++; }
}

int craft_preview(const Game *g, int *id, int *n) {
  int count[16], total;
  tally(g->craft, count, &total);
  if (count[LOG] == 1 && total == 1) { *id = PLANKS; *n = 4; return 1; }
  if (count[PLANKS] == 2 && total == 2) { *id = STICKS; *n = 4; return 1; }
  if (count[STICKS] == 1 && count[PLANKS] == 1 && total == 2) { *id = MALLET; *n = 1; return 1; }
  if (count[STICKS] == 1 && count[COBBLE] == 1 && total == 2) { *id = PICK; *n = 1; return 1; }
  if (count[COBBLE] == 2 && total == 2) { *id = STONE; *n = 1; return 1; }
  return 0;
}

void craft_put(Game *g, int grid) {
  int id;
  if (grid < 0 || grid > 3) return;
  if (g->craft[grid]) {
    id = g->craft[grid];
    if (add_item(g, id, 1)) g->craft[grid] = 0;
    return;
  }
  if (g->slot > 7 || g->hot_n[g->slot] == 0) return;
  g->craft[grid] = g->hot_id[g->slot];
  take_selected(g);
}

void craft_take(Game *g) {
  int id, n, i;
  if (!craft_preview(g, &id, &n)) return;
  if (!add_item(g, id, n)) return;
  for (i = 0; i < 4; i++) g->craft[i] = 0;
}

static int in_rect(int x, int y, int rx, int ry, int rw, int rh) {
  return x >= rx && y >= ry && x < rx + rw && y < ry + rh;
}

static void craft_click(Game *g, int x, int y) {
  int i, id, n;
  for (i = 0; i < 4; i++) {
    int sx = GRID_X + (i & 1) * GRID_P;
    int sy = GRID_Y + (i >> 1) * GRID_P;
    if (in_rect(x, y, sx, sy, GRID_S, GRID_S)) { craft_put(g, i); return; }
  }
  if (in_rect(x, y, OUT_X, OUT_Y, GRID_S, GRID_S) && craft_preview(g, &id, &n))
    craft_take(g);
}

static int mob_in_front(const Game *g) {
  int dx, dz, along, side, dy;
  if (!g->mob_hp) return 0;
  dx = g->mob_x - g->px;
  dz = g->mob_z - g->pz;
  along = (dx * isin(g->yaw) + dz * icos(g->yaw)) >> 8;
  side = (dx * icos(g->yaw) - dz * isin(g->yaw)) >> 8;
  dy = (g->mob_y + 200) - (g->py + 384);
  if (dy < 0) dy = -dy;
  return along > 80 && along < 700 && side > -180 && side < 180 && dy < 420;
}

static void dig(Game *g, const Input *in) {
  int hx, hy, hz, px, py, pz, id, need, drop, tool;
  g->aim_hit = 0;
  if (!look_ray(g, &hx, &hy, &hz, &px, &py, &pz)) {
    g->break_ticks = 0;
    return;
  }
  g->aim_hit = 1;
  g->aim_x = (short)hx; g->aim_y = (short)hy; g->aim_z = (short)hz;
  g->prev_x = (short)px; g->prev_y = (short)py; g->prev_z = (short)pz;
  if (in->place && !g->craft_on && px != -999) {
    int sel = (g->slot < 8 && g->hot_n[g->slot]) ? g->hot_id[g->slot] : 0;
    if (placeable(sel) && cell(g, px, py, pz) == AIR && !body_cell(g, px, py, pz)) {
      cell_set(g, px, py, pz, sel);
      take_selected(g);
    }
  }
  if (!in->dig) { g->break_ticks = 0; return; }
  if (mob_in_front(g)) {
    int along_block = 0;
    /* A solid cell closer than the creature blocks the punch. */
    if (g->aim_hit) {
      int dx = (hx << 8) - g->px, dz = (hz << 8) - g->pz;
      if (dx < 0) dx = -dx;
      if (dz < 0) dz = -dz;
      along_block = dx > dz ? dx : dz;
    }
    if (!g->aim_hit || along_block > 600) {
      if (g->punch == 0) {
        g->mob_hp--;
        g->punch = 18;
        g->beep = 1;
        if (g->mob_hp == 0) g->mob_dead = 220;
      }
      g->break_ticks = 0;
      return;
    }
  }
  id = cell(g, hx, hy, hz);
  tool = hot_tool(g);
  need = break_time(id, tool);
  if (!need) { g->break_ticks = 0; return; }
  if (g->brk_x != hx || g->brk_y != hy || g->brk_z != hz) {
    g->break_ticks = 0;
    g->brk_x = (short)hx; g->brk_y = (short)hy; g->brk_z = (short)hz;
  }
  g->break_ticks++;
  if (g->break_ticks >= need) {
    drop = drop_of(id);
    cell_set(g, hx, hy, hz, AIR);
    if (drop) add_item(g, drop, 1);
    g->break_ticks = 0;
  }
}

static int blocked_mob(const Game *g, int x, int y, int z) {
  int bx = x >> 8, by = y >> 8, bz = z >> 8;
  if (cell(g, bx, by, bz) != AIR) return 1;
  if (cell(g, bx, by + 1, bz) != AIR) return 1;
  return 0;
}

static void mob_tick(Game *g) {
  int s, c, nx, nz, dx, dz;
  if (g->punch) g->punch--;
  if (g->hurt) g->hurt--;
  if (!g->mob_hp) {
    if (g->mob_dead && --g->mob_dead == 0) {
      int mx = (g->px >> 8) + 14, mz = (g->pz >> 8) - 8, my;
      if (mx < 2) mx = 2;
      if (mz < 2) mz = 2;
      if (mx > WX - 3) mx = WX - 6;
      if (mz > WZ - 3) mz = WZ - 6;
      for (my = WY - 2; my > 1; my--)
        if (cell(g, mx, my, mz) != AIR && cell(g, mx, my + 1, mz) == AIR) break;
      g->mob_x = (short)(mx << 8);
      g->mob_y = (short)((my + 1) << 8);
      g->mob_z = (short)(mz << 8);
      g->mob_hp = 5;
      g->mob_yaw = 0;
    }
    return;
  }
  s = isin(g->mob_yaw);
  c = icos(g->mob_yaw);
  nx = g->mob_x + (s >> 5);
  nz = g->mob_z + (c >> 5);
  if (blocked_mob(g, nx, g->mob_y, nz)) g->mob_yaw = (short)((g->mob_yaw + 64) & 255);
  else { g->mob_x = (short)nx; g->mob_z = (short)nz; }
  if ((g->time & 47) == 0) g->mob_yaw = (short)((g->mob_yaw + 64) & 255);
  dx = g->px - g->mob_x; if (dx < 0) dx = -dx;
  dz = g->pz - g->mob_z; if (dz < 0) dz = -dz;
  if (dx < 300 && dz < 300 && g->hurt == 0) {
    g->hp--;
    g->hurt = 45;
    g->beep = 1;
    if (g->hp == 0) {
      g->px = g->spawn_x; g->py = g->spawn_y; g->pz = g->spawn_z;
      g->yaw = g->spawn_yaw; g->vy = 0; g->hp = 10; g->on_ground = 1;
    }
  }
}

static void sky_tick(Game *g) {
  int phase;
  g->time++;
  phase = g->time % 3600;
  if (phase < 1200 || phase >= 3000) { g->sky = 0; g->dark = 0; }
  else if (phase < 1500 || phase >= 2700) { g->sky = 1; g->dark = 0; }
  else { g->sky = 2; g->dark = 1; }
}

void game_tick(Game *g, const Input *in) {
  if (in->select >= 1 && in->select <= 8) g->slot = (unsigned char)(in->select - 1);
  if (in->craft) g->craft_on ^= 1;
  if (g->craft_on && in->click) craft_click(g, in->click_x, in->click_y);
  player_move(g, in);
  dig(g, in);
  mob_tick(g);
  sky_tick(g);
}
