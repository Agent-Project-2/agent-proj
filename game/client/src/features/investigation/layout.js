// Geometry for testing placement while the location assets are being reviewed.
const rooms = {
  square: { wall: "#6d877e", accent: "#a67d43", windows: 3 },
  office: { wall: "#63746b", accent: "#937758", windows: 2 },
  archive: { wall: "#506c69", accent: "#9a754b", windows: 1 },
  cafe: { wall: "#976f5b", accent: "#765141", windows: 3 },
  clinic: { wall: "#879b94", accent: "#597574", windows: 2 },
};
function polygon(ctx, points, color) {
  ctx.beginPath();
  points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.closePath();
  ctx.fillStyle = color;
  ctx.fill();
}
function box(ctx, x, y, w, h, color) {
  ctx.fillStyle = color;
  ctx.fillRect(x, y, w, h);
}
function drawMap(ctx, places) {
  box(ctx, 0, 0, 800, 320, "#b8c7b0");
  // Field parcels, riverbank and lane widths are plan-view landmarks.
  for (let i = 0; i < 10; i++) {
    const x = i * 96;
    polygon(
      ctx,
      [
        [x, -8],
        [x + 72, 3],
        [x + 30, 62],
        [x - 32, 54],
      ],
      i % 2 ? "#9fac8e" : "#a6b399",
    );
    polygon(
      ctx,
      [
        [x, 252],
        [x + 82, 267],
        [x + 45, 326],
        [x - 14, 306],
      ],
      i % 2 ? "#9da98a" : "#acb69c",
    );
  }
  polygon(
    ctx,
    [
      [0, 210],
      [180, 184],
      [385, 222],
      [570, 266],
      [800, 206],
      [800, 233],
      [567, 286],
      [378, 244],
      [172, 205],
      [0, 238],
    ],
    "#789c9a",
  );
  const center = places.find((p) => p.id === "square");
  for (const p of places) {
    const x = p.x * 8,
      y = p.y * 3.2;
    ctx.beginPath();
    ctx.moveTo(center.x * 8, center.y * 3.2);
    ctx.lineTo((center.x * 8 + x) / 2, y);
    ctx.lineTo(x, y);
    ctx.strokeStyle = "#e1d9bd";
    ctx.lineWidth = 9;
    ctx.stroke();
    if (p.id === "square") continue;
    box(ctx, x - 34, y - 29, 46, 17, "#69796c");
    box(ctx, x - 32, y - 27, 42, 11, "#8a9688");
    box(ctx, x + 18, y - 17, 19, 13, "#827c64");
  }
}
function drawRoom(ctx, place) {
  const room = rooms[place.id];
  if (!room) return;
  box(ctx, 0, 0, 800, 320, room.wall);
  const outdoors = place.id === "square";
  if (outdoors) {
    polygon(
      ctx,
      [
        [0, 110],
        [82, 65],
        [157, 110],
        [254, 50],
        [355, 112],
        [478, 60],
        [612, 121],
        [700, 63],
        [800, 95],
        [800, 205],
        [0, 205],
      ],
      "#71847b",
    );
    box(ctx, 0, 158, 800, 95, "#a4aea0");
  }
  for (let i = 0; i < room.windows; i++) {
    const x = 95 + i * 225;
    box(ctx, x, 85, 94, 67, "#485c56");
    box(ctx, x + 4, 89, 41, 58, "#b8c7b5");
    box(ctx, x + 50, 89, 40, 58, "#b8c7b5");
  }
  if (place.id === "archive") {
    for (let i = 0; i < 3; i++) {
      box(ctx, 445 + i * 76, 46, 65, 169, room.accent);
      for (let row = 0; row < 3; row++) box(ctx, 449 + i * 76, 68 + row * 45, 57, 26, "#56665b");
    }
  }
  box(ctx, 0, 236, 800, 84, "#777f70");
  box(ctx, 0, 238, 800, 7, "#c0bea2");
  box(ctx, 0, 275, 800, 4, "#626f65");
  if (outdoors) {
    const treeX = 365;
    box(ctx, treeX, 117, 13, 124, "#6a5743");
    polygon(
      ctx,
      [
        [treeX + 5, 154],
        [treeX - 31, 108],
        [treeX - 25, 103],
        [treeX + 9, 133],
        [treeX + 45, 90],
        [treeX + 50, 95],
      ],
      "#6a5743",
    );
    polygon(
      ctx,
      [
        [270, 105],
        [282, 83],
        [306, 82],
        [310, 63],
        [350, 67],
        [367, 44],
        [394, 53],
        [398, 72],
        [437, 66],
        [455, 88],
        [447, 110],
        [414, 114],
        [400, 135],
        [348, 122],
        [303, 132],
      ],
      "#7e8053",
    );
    for (const [x, y] of [
      [314, 105],
      [366, 90],
      [405, 105],
      [345, 116],
    ])
      box(ctx, x, y, 5, 6, "#bf823e");
  }
  // Place each provisional prop in the same coordinate space as its hit target.
  for (const item of place.objects) {
    const x = item.x * 8,
      y = item.y * 3.2;
    if (item.id === "poster") {
      box(ctx, x - 37, y - 38, 76, 50, room.accent);
      box(ctx, x - 34, y + 12, 5, 241 - y - 12, room.accent);
      box(ctx, x + 29, y + 12, 5, 241 - y - 12, room.accent);
      box(ctx, x - 24, y - 31, 24, 31, "#decfa3");
    } else if (item.id === "clock") {
      ctx.beginPath();
      ctx.arc(x, y, 17, 0, 2 * Math.PI);
      ctx.fillStyle = "#dce2d1";
      ctx.fill();
      box(ctx, x - 1, y - 10, 2, 10, "#536354");
      box(ctx, x, y, 8, 2, "#536354");
    } else {
      box(ctx, x - 32, y + 8, 65, 6, room.accent);
      box(ctx, x - 28, y + 14, 4, 25, room.accent);
      box(ctx, x + 23, y + 14, 4, 25, room.accent);
      box(ctx, x - 10, y - 1, 19, 8, "#dfd2a9");
    }
  }
}
export function drawLayout(canvas, state) {
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const id = canvas.parentElement.dataset.place;
  if (id === "map") drawMap(ctx, state.places);
  else
    drawRoom(
      ctx,
      state.places.find((p) => p.id === id),
    );
}
