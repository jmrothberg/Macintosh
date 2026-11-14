/* Host-side checks for the rules that do not need the Macintosh ROM. */
#include "game.h"
#include <stdio.h>
#include <string.h>

static int fails;

static void expect(int cond, const char *msg) {
  if (!cond) { printf("FAIL %s\n", msg); fails++; }
  else printf("ok   %s\n", msg);
}

static void test_cells(void) {
  Game g;
  int x, y, z, n = 0;
  memset(&g, 0, sizeof g);
  for (y = 0; y < WY; y += 3)
    for (z = 0; z < WZ; z += 5)
      for (x = 0; x < WX; x += 7) {
        int v = (x + y + z) % 15;
        cell_set(&g, x, y, z, v);
        if (cell(&g, x, y, z) != v) n++;
      }
  expect(n == 0, "nibble round trip");
  expect(cell(&g, -1, 0, 0) == BEDROCK, "outside is solid");
}

static void test_world(void) {
  Game g;
  int x, z, grass = 0, logs = 0, cobble = 0, water = 0, stone = 0;
  world_generate(&g);
  for (z = 0; z < WZ; z++)
    for (x = 0; x < WX; x++) {
      int y;
      for (y = 0; y < WY; y++) {
        int id = cell(&g, x, y, z);
        if (id == GRASS) grass++;
        if (id == LOG) logs++;
        if (id == COBBLE) cobble++;
        if (id == WATER) water++;
        if (id == STONE) stone++;
      }
    }
  expect(grass > 100, "grass exists");
  expect(logs > 10, "trees exist");
  expect(cobble > 0, "surface cobble exists");
  expect(water > 10, "pond exists");
  expect(stone > 100, "stone exists");
  expect(g.hp == 10, "player starts healthy");
  expect(cell(&g, g.px >> 8, (g.py >> 8) - 1, g.pz >> 8) != AIR, "feet stand on ground");
}

static void test_save(void) {
  Game g, h;
  unsigned char buf[SAVE_BYTES];
  world_generate(&g);
  g.px = 1234; g.yaw = 40; g.hot_id[0] = LOG; g.hot_n[0] = 3; g.time = 99;
  cell_set(&g, 4, 4, 4, COAL);
  save_export(&g, buf);
  expect(save_import(&h, buf, SAVE_BYTES) == 0, "save imports");
  expect(h.px == 1234 && h.yaw == 40 && h.time == 99, "save keeps the player");
  expect(h.hot_id[0] == LOG && h.hot_n[0] == 3, "save keeps the hotbar");
  expect(cell(&h, 4, 4, 4) == COAL, "save keeps blocks");
  buf[70] ^= 1;
  expect(save_import(&h, buf, SAVE_BYTES) != 0, "bad checksum is refused");
}

static void lay_floor(Game *g) {
  int x, y, z;
  for (y = 0; y <= 4; y++)
    for (x = 8; x <= 14; x++)
      for (z = 8; z <= 16; z++)
        cell_set(g, x, y, z, STONE);
}

static void test_break_and_craft(void) {
  Game g;
  Input in;
  int i, id, n, t;
  memset(&g, 0, sizeof g);
  memset(&in, 0, sizeof in);
  lay_floor(&g);
  g.px = 10 << 8; g.py = 5 << 8; g.pz = 10 << 8; g.yaw = 0; g.hp = 10; g.on_ground = 1;
  cell_set(&g, 10, 6, 12, STONE);
  in.dig = 1;
  for (i = 0; i < 40; i++) game_tick(&g, &in);
  expect(cell(&g, 10, 6, 12) == STONE, "fists do not break stone");
  cell_set(&g, 10, 6, 12, DIRT);
  g.break_ticks = 0;
  for (i = 0; i < 30; i++) game_tick(&g, &in);
  expect(cell(&g, 10, 6, 12) == AIR, "fists break dirt");
  expect(g.hot_id[0] == DIRT && g.hot_n[0] >= 1, "dirt lands in the hotbar");

  memset(&g, 0, sizeof g);
  g.hp = 10; g.slot = 0; g.hot_id[0] = LOG; g.hot_n[0] = 1;
  craft_put(&g, 0);
  expect(craft_preview(&g, &id, &n) && id == PLANKS && n == 4, "one log makes planks");
  craft_take(&g);
  expect(g.hot_n[0] >= 4 && g.hot_id[0] == PLANKS, "planks were taken");
  g.slot = 0;
  craft_put(&g, 0);
  craft_put(&g, 1);
  expect(craft_preview(&g, &id, &n) && id == STICKS, "two planks make sticks");
  craft_take(&g);
  /* Put a stick and a remaining plank into the grid. */
  for (t = 0; t < 8; t++) if (g.hot_id[t] == STICKS) g.slot = (unsigned char)t;
  craft_put(&g, 0);
  for (t = 0; t < 8; t++) if (g.hot_id[t] == PLANKS) g.slot = (unsigned char)t;
  craft_put(&g, 1);
  expect(craft_preview(&g, &id, &n) && id == MALLET, "stick and plank make a mallet");
  craft_take(&g);
  g.hot_id[2] = COBBLE; g.hot_n[2] = 2; g.slot = 2;
  for (t = 0; t < 8; t++) if (g.hot_id[t] == STICKS) g.slot = (unsigned char)t;
  craft_put(&g, 0);
  g.slot = 2;
  craft_put(&g, 1);
  expect(craft_preview(&g, &id, &n) && id == PICK, "stick and cobble make a pick");
  craft_take(&g);

  memset(&g, 0, sizeof g);
  memset(&in, 0, sizeof in);
  lay_floor(&g);
  g.px = 10 << 8; g.py = 5 << 8; g.pz = 10 << 8; g.yaw = 0; g.hp = 10; g.on_ground = 1;
  g.hot_id[0] = PICK; g.hot_n[0] = 1; g.slot = 0;
  cell_set(&g, 10, 6, 12, STONE);
  in.dig = 1;
  for (i = 0; i < 30; i++) game_tick(&g, &in);
  expect(cell(&g, 10, 6, 12) == AIR, "a pick breaks stone");
  expect(g.hot_id[1] == COBBLE || g.hot_id[0] == COBBLE, "stone drops cobble");
}

static void test_wall(void) {
  Game g;
  Input in;
  int x0;
  memset(&g, 0, sizeof g);
  memset(&in, 0, sizeof in);
  /* One step from the wall, so a missed collision would change px. */
  g.px = (10 << 8) + 160; g.py = 2 << 8; g.pz = 10 << 8; g.yaw = 64; g.on_ground = 1; g.hp = 10;
  cell_set(&g, 11, 2, 10, STONE);
  cell_set(&g, 11, 3, 10, STONE);
  cell_set(&g, 11, 4, 10, STONE);
  in.move_z = 1;
  x0 = g.px;
  game_tick(&g, &in);
  expect(g.px == x0, "a wall stops the player");
}

static void test_mob(void) {
  Game g;
  Input in;
  memset(&g, 0, sizeof g);
  memset(&in, 0, sizeof in);
  world_generate(&g);
  g.mob_x = g.px; g.mob_z = g.pz; g.mob_y = g.py; g.mob_hp = 5; g.hp = 10; g.hurt = 0;
  game_tick(&g, &in);
  expect(g.hp == 9 && g.beep == 1, "the creature hurts on contact");
}

int main(void) {
  test_cells();
  test_world();
  test_save();
  test_break_and_craft();
  test_wall();
  test_mob();
  if (fails) { printf("%d failed\n", fails); return 1; }
  printf("all host checks passed\n");
  return 0;
}
