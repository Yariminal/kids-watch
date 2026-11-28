.pragma library

// Questions while a video is checked. Wrong answers do not decide the video.
// 3–5: pictures and numbers (no reading). 6–7, 8–10, 11–13, 14–16: their own lists.
// Kinds are mixed, and each video starts at a different place in the list.
// The right answer moves around so it is not always the first button.

function clampAge(age) {
  var n = Math.round(Number(age))
  if (!isFinite(n) || n < 3) return 3
  if (n > 18) return 18
  return n
}

function place(index, choices) {
  var copy = choices.slice()
  var shift = Math.abs(Number(index) || 0) % copy.length
  return copy.slice(shift).concat(copy.slice(0, shift))
}

function uniqueChoices(answer, extras) {
  var wrong = []
  for (var i = 0; i < extras.length; i++) {
    var value = extras[i]
    if (value !== answer && wrong.indexOf(value) === -1) wrong.push(value)
    if (wrong.length === 2) break
  }
  var bump = 1
  while (wrong.length < 2) {
    var next = answer + bump
    bump++
    if (next !== answer && wrong.indexOf(next) === -1) wrong.push(next)
  }
  return [
    { text: String(answer), ok: true },
    { text: String(wrong[0]), ok: false },
    { text: String(wrong[1]), ok: false }
  ]
}

function addQ(a, b) {
  var sum = a + b
  return { kind: "add", a: a, b: b, choices: uniqueChoices(sum, [sum + 1, sum - 1, sum + 2]) }
}

function subQ(a, b) {
  var left = a - b
  return { kind: "sub", a: a, b: b, choices: uniqueChoices(left, [left + 1, left + 2, a]) }
}

function timesQ(a, b) {
  var product = a * b
  return { kind: "times", a: a, b: b, choices: uniqueChoices(product, [product + a, product - b, a + b]) }
}

function divQ(a, b) {
  var quot = a / b
  return { kind: "div", a: a, b: b, choices: uniqueChoices(quot, [quot + 1, quot + b, b]) }
}

function visualChoice(rightText, wrongText) {
  return [
    { text: String(rightText), ok: true },
    { text: String(wrongText), ok: false }
  ]
}

function interleave(groups) {
  var lists = []
  for (var g = 0; g < groups.length; g++) lists.push(groups[g].slice())
  var out = []
  var left = true
  while (left) {
    left = false
    for (var i = 0; i < lists.length; i++) {
      if (!lists[i].length) continue
      out.push(lists[i].shift())
      left = true
    }
  }
  return out
}

// Spread word questions through the sums so one kind does not run on.
function weave(facts, mathGroups) {
  var math = interleave(mathGroups)
  var out = []
  var fi = 0
  var mi = 0
  var extra = Math.max(0, facts.length - math.length)
  var gaps = Math.max(1, math.length)
  var acc = 0
  if (!math.length) return facts.slice()
  while (mi < math.length || fi < facts.length) {
    if (fi < facts.length) out.push(facts[fi++])
    if (mi < math.length && extra > 0) {
      acc += extra
      if (acc >= gaps) {
        acc -= gaps
        if (fi < facts.length) out.push(facts[fi++])
      }
    }
    if (mi < math.length) out.push(math[mi++])
  }
  return out
}

function countQuestions() {
  var colors = ["#e6b325", "#3b7ddd", "#d4534e", "#3d9a5b"]
  var out = []
  for (var c = 0; c < colors.length; c++) {
    for (var n = 1; n <= 6; n++) {
      var wrong = (c % 2 === 0) ? (n === 6 ? 4 : n + 1) : (n === 1 ? 3 : n - 1)
      out.push({
        kind: "count",
        count: n,
        promptColor: colors[c],
        choices: visualChoice(n, wrong)
      })
    }
  }
  return out
}

function biggerQuestions() {
  var pairs = [
    [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [7, 8], [8, 9], [9, 10],
    [1, 3], [2, 4], [3, 5], [4, 6], [5, 7], [6, 8], [7, 9], [8, 10],
    [1, 4], [2, 5], [3, 6], [4, 7], [5, 8], [6, 9], [7, 10]
  ]
  var out = []
  for (var i = 0; i < pairs.length; i++) {
    var left = pairs[i][0]
    var right = pairs[i][1]
    var big = left > right ? left : right
    var small = left > right ? right : left
    out.push({
      kind: "bigger",
      choices: [
        { text: String(big), ok: true },
        { text: String(small), ok: false }
      ]
    })
  }
  return out
}

function moreQuestions() {
  var colors = ["#3b7ddd", "#e6b325", "#d4534e", "#3d9a5b"]
  var out = []
  var n = 0
  for (var small = 1; small <= 7; small++) {
    for (var big = small + 2; big <= 7; big++) {
      var color = colors[n % colors.length]
      n++
      out.push({
        kind: "more",
        choices: [
          { dots: big, dotColor: color, ok: true },
          { dots: small, dotColor: color, ok: false }
        ]
      })
    }
  }
  return out
}

function shapeQuestions() {
  var shapes = ["circle", "square", "triangle", "diamond", "star", "heart"]
  var out = []
  for (var s = 0; s < shapes.length; s++) {
    for (var k = 1; k <= 3; k++) {
      out.push({
        kind: "shape",
        promptShape: shapes[s],
        choices: [
          { shape: shapes[s], ok: true },
          { shape: shapes[(s + k) % shapes.length], ok: false }
        ]
      })
    }
  }
  return out
}

function colorQuestions() {
  var colors = ["#e6b325", "#3b7ddd", "#d4534e", "#3d9a5b", "#e07a2f", "#7a4cc2", "#e070a0", "#2aa7a1"]
  var out = []
  for (var c = 0; c < colors.length; c++) {
    for (var k = 1; k <= 3; k++) {
      out.push({
        kind: "color",
        promptColor: colors[c],
        choices: [
          { color: colors[c], ok: true },
          { color: colors[(c + k) % colors.length], ok: false }
        ]
      })
    }
  }
  return out
}

function visualBank() {
  return interleave([
    countQuestions(),
    biggerQuestions(),
    moreQuestions(),
    shapeQuestions(),
    colorQuestions()
  ])
}

var EARLY_FACTS = [
  { kind: "words", promptKey: "challenge.e.sky", choices: [{ key: "challenge.e.sky.a", ok: true }, { key: "challenge.e.sky.b", ok: false }, { key: "challenge.e.sky.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.banana", choices: [{ key: "challenge.e.banana.a", ok: true }, { key: "challenge.e.banana.b", ok: false }, { key: "challenge.e.banana.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.grass", choices: [{ key: "challenge.e.grass.a", ok: true }, { key: "challenge.e.grass.b", ok: false }, { key: "challenge.e.grass.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.doglegs", choices: [{ text: "4", ok: true }, { text: "2", ok: false }, { text: "6", ok: false }] },
  { kind: "words", promptKey: "challenge.e.birdlegs", choices: [{ text: "2", ok: true }, { text: "4", ok: false }, { text: "6", ok: false }] },
  { kind: "words", promptKey: "challenge.e.week", choices: [{ text: "7", ok: true }, { text: "5", ok: false }, { text: "10", ok: false }] },
  { kind: "words", promptKey: "challenge.e.eyes", choices: [{ text: "2", ok: true }, { text: "1", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.e.ears", choices: [{ text: "2", ok: true }, { text: "1", ok: false }, { text: "3", ok: false }] },
  { kind: "words", promptKey: "challenge.e.bike", choices: [{ text: "2", ok: true }, { text: "3", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.e.car", choices: [{ text: "4", ok: true }, { text: "2", ok: false }, { text: "6", ok: false }] },
  { kind: "words", promptKey: "challenge.e.tri", choices: [{ text: "3", ok: true }, { text: "4", ok: false }, { text: "5", ok: false }] },
  { kind: "words", promptKey: "challenge.e.square", choices: [{ text: "4", ok: true }, { text: "3", ok: false }, { text: "6", ok: false }] },
  { kind: "words", promptKey: "challenge.e.moo", choices: [{ key: "challenge.e.moo.a", ok: true }, { key: "challenge.e.moo.b", ok: false }, { key: "challenge.e.moo.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.woof", choices: [{ key: "challenge.e.woof.a", ok: true }, { key: "challenge.e.woof.b", ok: false }, { key: "challenge.e.woof.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.meow", choices: [{ key: "challenge.e.meow.a", ok: true }, { key: "challenge.e.meow.b", ok: false }, { key: "challenge.e.meow.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.puppy", choices: [{ key: "challenge.e.puppy.a", ok: true }, { key: "challenge.e.puppy.b", ok: false }, { key: "challenge.e.puppy.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.kitten", choices: [{ key: "challenge.e.kitten.a", ok: true }, { key: "challenge.e.kitten.b", ok: false }, { key: "challenge.e.kitten.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.fruit", choices: [{ key: "challenge.e.fruit.a", ok: true }, { key: "challenge.e.fruit.b", ok: false }, { key: "challenge.e.fruit.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.veg", choices: [{ key: "challenge.e.veg.a", ok: true }, { key: "challenge.e.veg.b", ok: false }, { key: "challenge.e.veg.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.bees", choices: [{ key: "challenge.e.bees.a", ok: true }, { key: "challenge.e.bees.b", ok: false }, { key: "challenge.e.bees.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.eggs", choices: [{ key: "challenge.e.eggs.a", ok: true }, { key: "challenge.e.eggs.b", ok: false }, { key: "challenge.e.eggs.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.cows", choices: [{ key: "challenge.e.cows.a", ok: true }, { key: "challenge.e.cows.b", ok: false }, { key: "challenge.e.cows.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.fish", choices: [{ key: "challenge.e.fish.a", ok: true }, { key: "challenge.e.fish.b", ok: false }, { key: "challenge.e.fish.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.rain", choices: [{ key: "challenge.e.rain.a", ok: true }, { key: "challenge.e.rain.b", ok: false }, { key: "challenge.e.rain.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.sleep", choices: [{ key: "challenge.e.sleep.a", ok: true }, { key: "challenge.e.sleep.b", ok: false }, { key: "challenge.e.sleep.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.sun", choices: [{ key: "challenge.e.sun.a", ok: true }, { key: "challenge.e.sun.b", ok: false }, { key: "challenge.e.sun.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.ice", choices: [{ key: "challenge.e.ice.a", ok: true }, { key: "challenge.e.ice.b", ok: false }, { key: "challenge.e.ice.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.read", choices: [{ key: "challenge.e.read.a", ok: true }, { key: "challenge.e.read.b", ok: false }, { key: "challenge.e.read.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.kick", choices: [{ key: "challenge.e.kick.a", ok: true }, { key: "challenge.e.kick.b", ok: false }, { key: "challenge.e.kick.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.hand", choices: [{ text: "5", ok: true }, { text: "3", ok: false }, { text: "8", ok: false }] },
  { kind: "words", promptKey: "challenge.e.color", choices: [{ key: "challenge.e.color.a", ok: true }, { key: "challenge.e.color.b", ok: false }, { key: "challenge.e.color.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.fly", choices: [{ key: "challenge.e.fly.a", ok: true }, { key: "challenge.e.fly.b", ok: false }, { key: "challenge.e.fly.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.big", choices: [{ key: "challenge.e.big.a", ok: true }, { key: "challenge.e.big.b", ok: false }, { key: "challenge.e.big.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.snow", choices: [{ key: "challenge.e.snow.a", ok: true }, { key: "challenge.e.snow.b", ok: false }, { key: "challenge.e.snow.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.thirsty", choices: [{ key: "challenge.e.thirsty.a", ok: true }, { key: "challenge.e.thirsty.b", ok: false }, { key: "challenge.e.thirsty.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.moon", choices: [{ key: "challenge.e.moon.a", ok: true }, { key: "challenge.e.moon.b", ok: false }, { key: "challenge.e.moon.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.stop", choices: [{ key: "challenge.e.stop.a", ok: true }, { key: "challenge.e.stop.b", ok: false }, { key: "challenge.e.stop.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.go", choices: [{ key: "challenge.e.go.a", ok: true }, { key: "challenge.e.go.b", ok: false }, { key: "challenge.e.go.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.nest", choices: [{ key: "challenge.e.nest.a", ok: true }, { key: "challenge.e.nest.b", ok: false }, { key: "challenge.e.nest.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.wool", choices: [{ key: "challenge.e.wool.a", ok: true }, { key: "challenge.e.wool.b", ok: false }, { key: "challenge.e.wool.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.catlegs", choices: [{ text: "4", ok: true }, { text: "2", ok: false }, { text: "8", ok: false }] },
  { kind: "words", promptKey: "challenge.e.arms", choices: [{ text: "2", ok: true }, { text: "4", ok: false }, { text: "1", ok: false }] },
  { kind: "words", promptKey: "challenge.e.thumbs", choices: [{ text: "2", ok: true }, { text: "1", ok: false }, { text: "5", ok: false }] },
  { kind: "words", promptKey: "challenge.e.feet", choices: [{ text: "2", ok: true }, { text: "1", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.e.toes", choices: [{ text: "5", ok: true }, { text: "3", ok: false }, { text: "8", ok: false }] },
  { kind: "words", promptKey: "challenge.e.tri3", choices: [{ text: "3", ok: true }, { text: "2", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.e.rect", choices: [{ text: "4", ok: true }, { text: "3", ok: false }, { text: "6", ok: false }] },
  { kind: "words", promptKey: "challenge.e.corners", choices: [{ text: "3", ok: true }, { text: "4", ok: false }, { text: "2", ok: false }] },
  { kind: "words", promptKey: "challenge.e.trunk", choices: [{ key: "challenge.e.trunk.a", ok: true }, { key: "challenge.e.trunk.b", ok: false }, { key: "challenge.e.trunk.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.hop", choices: [{ key: "challenge.e.hop.a", ok: true }, { key: "challenge.e.hop.b", ok: false }, { key: "challenge.e.hop.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.duck", choices: [{ key: "challenge.e.duck.a", ok: true }, { key: "challenge.e.duck.b", ok: false }, { key: "challenge.e.duck.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.farm", choices: [{ key: "challenge.e.farm.a", ok: true }, { key: "challenge.e.farm.b", ok: false }, { key: "challenge.e.farm.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.swim", choices: [{ key: "challenge.e.swim.a", ok: true }, { key: "challenge.e.swim.b", ok: false }, { key: "challenge.e.swim.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.plantwater", choices: [{ key: "challenge.e.plantwater.a", ok: true }, { key: "challenge.e.plantwater.b", ok: false }, { key: "challenge.e.plantwater.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.leaf", choices: [{ key: "challenge.e.leaf.a", ok: true }, { key: "challenge.e.leaf.b", ok: false }, { key: "challenge.e.leaf.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.eyesee", choices: [{ key: "challenge.e.eyesee.a", ok: true }, { key: "challenge.e.eyesee.b", ok: false }, { key: "challenge.e.eyesee.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.earhear", choices: [{ key: "challenge.e.earhear.a", ok: true }, { key: "challenge.e.earhear.b", ok: false }, { key: "challenge.e.earhear.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.nose", choices: [{ key: "challenge.e.nose.a", ok: true }, { key: "challenge.e.nose.b", ok: false }, { key: "challenge.e.nose.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.honey", choices: [{ key: "challenge.e.honey.a", ok: true }, { key: "challenge.e.honey.b", ok: false }, { key: "challenge.e.honey.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.strawberry", choices: [{ key: "challenge.e.strawberry.a", ok: true }, { key: "challenge.e.strawberry.b", ok: false }, { key: "challenge.e.strawberry.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.shoes", choices: [{ key: "challenge.e.shoes.a", ok: true }, { key: "challenge.e.shoes.b", ok: false }, { key: "challenge.e.shoes.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.hat", choices: [{ key: "challenge.e.hat.a", ok: true }, { key: "challenge.e.hat.b", ok: false }, { key: "challenge.e.hat.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.gloves", choices: [{ key: "challenge.e.gloves.a", ok: true }, { key: "challenge.e.gloves.b", ok: false }, { key: "challenge.e.gloves.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.pencil", choices: [{ key: "challenge.e.pencil.a", ok: true }, { key: "challenge.e.pencil.b", ok: false }, { key: "challenge.e.pencil.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.pea", choices: [{ key: "challenge.e.pea.a", ok: true }, { key: "challenge.e.pea.b", ok: false }, { key: "challenge.e.pea.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.redsign", choices: [{ key: "challenge.e.redsign.a", ok: true }, { key: "challenge.e.redsign.b", ok: false }, { key: "challenge.e.redsign.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.calf", choices: [{ key: "challenge.e.calf.a", ok: true }, { key: "challenge.e.calf.b", ok: false }, { key: "challenge.e.calf.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.lamb", choices: [{ key: "challenge.e.lamb.a", ok: true }, { key: "challenge.e.lamb.b", ok: false }, { key: "challenge.e.lamb.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.chick", choices: [{ key: "challenge.e.chick.a", ok: true }, { key: "challenge.e.chick.b", ok: false }, { key: "challenge.e.chick.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.foal", choices: [{ key: "challenge.e.foal.a", ok: true }, { key: "challenge.e.foal.b", ok: false }, { key: "challenge.e.foal.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.bed", choices: [{ key: "challenge.e.bed.a", ok: true }, { key: "challenge.e.bed.b", ok: false }, { key: "challenge.e.bed.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.clock", choices: [{ key: "challenge.e.clock.a", ok: true }, { key: "challenge.e.clock.b", ok: false }, { key: "challenge.e.clock.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.cheese", choices: [{ key: "challenge.e.cheese.a", ok: true }, { key: "challenge.e.cheese.b", ok: false }, { key: "challenge.e.cheese.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.plane", choices: [{ key: "challenge.e.plane.a", ok: true }, { key: "challenge.e.plane.b", ok: false }, { key: "challenge.e.plane.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.boat", choices: [{ key: "challenge.e.boat.a", ok: true }, { key: "challenge.e.boat.b", ok: false }, { key: "challenge.e.boat.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.train", choices: [{ key: "challenge.e.train.a", ok: true }, { key: "challenge.e.train.b", ok: false }, { key: "challenge.e.train.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.breakfast", choices: [{ key: "challenge.e.breakfast.a", ok: true }, { key: "challenge.e.breakfast.b", ok: false }, { key: "challenge.e.breakfast.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.hive", choices: [{ key: "challenge.e.hive.a", ok: true }, { key: "challenge.e.hive.b", ok: false }, { key: "challenge.e.hive.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.circle", choices: [{ key: "challenge.e.circle.a", ok: true }, { key: "challenge.e.circle.b", ok: false }, { key: "challenge.e.circle.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.snowman", choices: [{ key: "challenge.e.snowman.a", ok: true }, { key: "challenge.e.snowman.b", ok: false }, { key: "challenge.e.snowman.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.web", choices: [{ key: "challenge.e.web.a", ok: true }, { key: "challenge.e.web.b", ok: false }, { key: "challenge.e.web.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.rainwet", choices: [{ key: "challenge.e.rainwet.a", ok: true }, { key: "challenge.e.rainwet.b", ok: false }, { key: "challenge.e.rainwet.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.daystar", choices: [{ key: "challenge.e.daystar.a", ok: true }, { key: "challenge.e.daystar.b", ok: false }, { key: "challenge.e.daystar.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.smile", choices: [{ key: "challenge.e.smile.a", ok: true }, { key: "challenge.e.smile.b", ok: false }, { key: "challenge.e.smile.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.soup", choices: [{ key: "challenge.e.soup.a", ok: true }, { key: "challenge.e.soup.b", ok: false }, { key: "challenge.e.soup.c", ok: false }] },
  { kind: "words", promptKey: "challenge.e.summer", choices: [{ key: "challenge.e.summer.a", ok: true }, { key: "challenge.e.summer.b", ok: false }, { key: "challenge.e.summer.c", ok: false }] },
]

var MID_FACTS = [
  { kind: "words", promptKey: "challenge.m.hour", choices: [{ text: "60", ok: true }, { text: "30", ok: false }, { text: "100", ok: false }] },
  { kind: "words", promptKey: "challenge.m.day", choices: [{ text: "24", ok: true }, { text: "12", ok: false }, { text: "60", ok: false }] },
  { kind: "words", promptKey: "challenge.m.months", choices: [{ text: "12", ok: true }, { text: "10", ok: false }, { text: "7", ok: false }] },
  { kind: "words", promptKey: "challenge.m.year", choices: [{ text: "365", ok: true }, { text: "100", ok: false }, { text: "52", ok: false }] },
  { kind: "words", promptKey: "challenge.m.continents", choices: [{ text: "7", ok: true }, { text: "5", ok: false }, { text: "12", ok: false }] },
  { kind: "words", promptKey: "challenge.m.planet", choices: [{ key: "challenge.m.planet.a", ok: true }, { key: "challenge.m.planet.b", ok: false }, { key: "challenge.m.planet.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.star", choices: [{ key: "challenge.m.star.a", ok: true }, { key: "challenge.m.star.b", ok: false }, { key: "challenge.m.star.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.plants", choices: [{ key: "challenge.m.plants.a", ok: true }, { key: "challenge.m.plants.b", ok: false }, { key: "challenge.m.plants.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.breathe", choices: [{ key: "challenge.m.breathe.a", ok: true }, { key: "challenge.m.breathe.b", ok: false }, { key: "challenge.m.breathe.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.mammal", choices: [{ key: "challenge.m.mammal.a", ok: true }, { key: "challenge.m.mammal.b", ok: false }, { key: "challenge.m.mammal.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.spider", choices: [{ text: "8", ok: true }, { text: "6", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.m.insect", choices: [{ text: "6", ok: true }, { text: "8", ok: false }, { text: "10", ok: false }] },
  { kind: "words", promptKey: "challenge.m.frog", choices: [{ key: "challenge.m.frog.a", ok: true }, { key: "challenge.m.frog.b", ok: false }, { key: "challenge.m.frog.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.freeze", choices: [{ key: "challenge.m.freeze.a", ok: true }, { key: "challenge.m.freeze.b", ok: false }, { key: "challenge.m.freeze.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.boil", choices: [{ key: "challenge.m.boil.a", ok: true }, { key: "challenge.m.boil.b", ok: false }, { key: "challenge.m.boil.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.meter", choices: [{ text: "100", ok: true }, { text: "10", ok: false }, { text: "1000", ok: false }] },
  { kind: "words", promptKey: "challenge.m.north", choices: [{ key: "challenge.m.north.a", ok: true }, { key: "challenge.m.north.b", ok: false }, { key: "challenge.m.north.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.shortmonth", choices: [{ key: "challenge.m.shortmonth.a", ok: true }, { key: "challenge.m.shortmonth.b", ok: false }, { key: "challenge.m.shortmonth.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.rainbow", choices: [{ text: "7", ok: true }, { text: "5", ok: false }, { text: "3", ok: false }] },
  { kind: "words", promptKey: "challenge.m.decade", choices: [{ key: "challenge.m.decade.a", ok: true }, { key: "challenge.m.decade.b", ok: false }, { key: "challenge.m.decade.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.ocean", choices: [{ key: "challenge.m.ocean.a", ok: true }, { key: "challenge.m.ocean.b", ok: false }, { key: "challenge.m.ocean.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.leaves", choices: [{ key: "challenge.m.leaves.a", ok: true }, { key: "challenge.m.leaves.b", ok: false }, { key: "challenge.m.leaves.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.wolves", choices: [{ key: "challenge.m.wolves.a", ok: true }, { key: "challenge.m.wolves.b", ok: false }, { key: "challenge.m.wolves.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.hex", choices: [{ key: "challenge.m.hex.a", ok: true }, { key: "challenge.m.hex.b", ok: false }, { key: "challenge.m.hex.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.half", choices: [{ text: "10", ok: true }, { text: "5", ok: false }, { text: "15", ok: false }] },
  { kind: "words", promptKey: "challenge.m.double", choices: [{ text: "16", ok: true }, { text: "12", ok: false }, { text: "18", ok: false }] },
  { kind: "words", promptKey: "challenge.m.fast", choices: [{ key: "challenge.m.fast.a", ok: true }, { key: "challenge.m.fast.b", ok: false }, { key: "challenge.m.fast.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.heart", choices: [{ key: "challenge.m.heart.a", ok: true }, { key: "challenge.m.heart.b", ok: false }, { key: "challenge.m.heart.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.teeth", choices: [{ key: "challenge.m.teeth.a", ok: true }, { key: "challenge.m.teeth.b", ok: false }, { key: "challenge.m.teeth.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.map", choices: [{ key: "challenge.m.map.a", ok: true }, { key: "challenge.m.map.b", ok: false }, { key: "challenge.m.map.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.seconds", choices: [{ text: "60", ok: true }, { text: "30", ok: false }, { text: "100", ok: false }] },
  { kind: "words", promptKey: "challenge.m.weeks", choices: [{ text: "52", ok: true }, { text: "12", ok: false }, { text: "24", ok: false }] },
  { kind: "words", promptKey: "challenge.m.alphabet", choices: [{ text: "26", ok: true }, { text: "20", ok: false }, { text: "30", ok: false }] },
  { kind: "words", promptKey: "challenge.m.circledeg", choices: [{ text: "360", ok: true }, { text: "180", ok: false }, { text: "90", ok: false }] },
  { kind: "words", promptKey: "challenge.m.feb", choices: [{ text: "28", ok: true }, { text: "30", ok: false }, { text: "31", ok: false }] },
  { kind: "words", promptKey: "challenge.m.earthmoon", choices: [{ text: "1", ok: true }, { text: "2", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.m.pentagon", choices: [{ text: "5", ok: true }, { text: "6", ok: false }, { text: "8", ok: false }] },
  { kind: "words", promptKey: "challenge.m.octagon", choices: [{ text: "8", ok: true }, { text: "6", ok: false }, { text: "10", ok: false }] },
  { kind: "words", promptKey: "challenge.m.thousand", choices: [{ text: "3", ok: true }, { text: "2", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.m.half100", choices: [{ text: "50", ok: true }, { text: "25", ok: false }, { text: "75", ok: false }] },
  { kind: "words", promptKey: "challenge.m.double12", choices: [{ text: "24", ok: true }, { text: "20", ok: false }, { text: "18", ok: false }] },
  { kind: "words", promptKey: "challenge.m.square4", choices: [{ text: "16", ok: true }, { text: "8", ok: false }, { text: "12", ok: false }] },
  { kind: "words", promptKey: "challenge.m.triple", choices: [{ text: "15", ok: true }, { text: "10", ok: false }, { text: "20", ok: false }] },
  { kind: "words", promptKey: "challenge.m.km", choices: [{ text: "1000", ok: true }, { text: "100", ok: false }, { text: "10", ok: false }] },
  { kind: "words", promptKey: "challenge.m.gram", choices: [{ text: "1000", ok: true }, { text: "100", ok: false }, { text: "500", ok: false }] },
  { kind: "words", promptKey: "challenge.m.noon", choices: [{ text: "12", ok: true }, { text: "6", ok: false }, { text: "24", ok: false }] },
  { kind: "words", promptKey: "challenge.m.compass", choices: [{ text: "4", ok: true }, { text: "3", ok: false }, { text: "8", ok: false }] },
  { kind: "words", promptKey: "challenge.m.odd", choices: [{ text: "7", ok: true }, { text: "4", ok: false }, { text: "10", ok: false }] },
  { kind: "words", promptKey: "challenge.m.even8", choices: [{ text: "8", ok: true }, { text: "3", ok: false }, { text: "11", ok: false }] },
  { kind: "words", promptKey: "challenge.m.bat", choices: [{ key: "challenge.m.bat.a", ok: true }, { key: "challenge.m.bat.b", ok: false }, { key: "challenge.m.bat.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.dolphin", choices: [{ key: "challenge.m.dolphin.a", ok: true }, { key: "challenge.m.dolphin.b", ok: false }, { key: "challenge.m.dolphin.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.snake", choices: [{ key: "challenge.m.snake.a", ok: true }, { key: "challenge.m.snake.b", ok: false }, { key: "challenge.m.snake.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.saturn", choices: [{ key: "challenge.m.saturn.a", ok: true }, { key: "challenge.m.saturn.b", ok: false }, { key: "challenge.m.saturn.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.mercury", choices: [{ key: "challenge.m.mercury.a", ok: true }, { key: "challenge.m.mercury.b", ok: false }, { key: "challenge.m.mercury.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.china", choices: [{ key: "challenge.m.china.a", ok: true }, { key: "challenge.m.china.b", ok: false }, { key: "challenge.m.china.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.paris", choices: [{ key: "challenge.m.paris.a", ok: true }, { key: "challenge.m.paris.b", ok: false }, { key: "challenge.m.paris.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.amazon", choices: [{ key: "challenge.m.amazon.a", ok: true }, { key: "challenge.m.amazon.b", ok: false }, { key: "challenge.m.amazon.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.sahara", choices: [{ key: "challenge.m.sahara.a", ok: true }, { key: "challenge.m.sahara.b", ok: false }, { key: "challenge.m.sahara.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.guitar", choices: [{ key: "challenge.m.guitar.a", ok: true }, { key: "challenge.m.guitar.b", ok: false }, { key: "challenge.m.guitar.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.april", choices: [{ key: "challenge.m.april.a", ok: true }, { key: "challenge.m.april.b", ok: false }, { key: "challenge.m.april.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.rootplant", choices: [{ key: "challenge.m.rootplant.a", ok: true }, { key: "challenge.m.rootplant.b", ok: false }, { key: "challenge.m.rootplant.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.seed", choices: [{ key: "challenge.m.seed.a", ok: true }, { key: "challenge.m.seed.b", ok: false }, { key: "challenge.m.seed.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.solid", choices: [{ key: "challenge.m.solid.a", ok: true }, { key: "challenge.m.solid.b", ok: false }, { key: "challenge.m.solid.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.liquid", choices: [{ key: "challenge.m.liquid.a", ok: true }, { key: "challenge.m.liquid.b", ok: false }, { key: "challenge.m.liquid.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.gas", choices: [{ key: "challenge.m.gas.a", ok: true }, { key: "challenge.m.gas.b", ok: false }, { key: "challenge.m.gas.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.cold", choices: [{ key: "challenge.m.cold.a", ok: true }, { key: "challenge.m.cold.b", ok: false }, { key: "challenge.m.cold.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.divide", choices: [{ key: "challenge.m.divide.a", ok: true }, { key: "challenge.m.divide.b", ok: false }, { key: "challenge.m.divide.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.basket", choices: [{ text: "5", ok: true }, { text: "7", ok: false }, { text: "11", ok: false }] },
  { kind: "words", promptKey: "challenge.m.elephant", choices: [{ key: "challenge.m.elephant.a", ok: true }, { key: "challenge.m.elephant.b", ok: false }, { key: "challenge.m.elephant.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.penguin", choices: [{ key: "challenge.m.penguin.a", ok: true }, { key: "challenge.m.penguin.b", ok: false }, { key: "challenge.m.penguin.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.lungs", choices: [{ key: "challenge.m.lungs.a", ok: true }, { key: "challenge.m.lungs.b", ok: false }, { key: "challenge.m.lungs.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.skeleton", choices: [{ key: "challenge.m.skeleton.a", ok: true }, { key: "challenge.m.skeleton.b", ok: false }, { key: "challenge.m.skeleton.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.muscle", choices: [{ key: "challenge.m.muscle.a", ok: true }, { key: "challenge.m.muscle.b", ok: false }, { key: "challenge.m.muscle.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.thermo", choices: [{ key: "challenge.m.thermo.a", ok: true }, { key: "challenge.m.thermo.b", ok: false }, { key: "challenge.m.thermo.c", ok: false }] },
  { kind: "words", promptKey: "challenge.m.foal", choices: [{ key: "challenge.m.foal.a", ok: true }, { key: "challenge.m.foal.b", ok: false }, { key: "challenge.m.foal.c", ok: false }] },
]

var UPPER_FACTS = [
  { kind: "words", promptKey: "challenge.u.right", choices: [{ text: "90", ok: true }, { text: "45", ok: false }, { text: "180", ok: false }] },
  { kind: "words", promptKey: "challenge.u.triangle", choices: [{ text: "180", ok: true }, { text: "90", ok: false }, { text: "360", ok: false }] },
  { kind: "words", promptKey: "challenge.u.prime", choices: [{ text: "2", ok: true }, { text: "1", ok: false }, { text: "0", ok: false }] },
  { kind: "words", promptKey: "challenge.u.prime2", choices: [{ text: "11", ok: true }, { text: "9", ok: false }, { text: "15", ok: false }] },
  { kind: "words", promptKey: "challenge.u.gross", choices: [{ text: "144", ok: true }, { text: "124", ok: false }, { text: "132", ok: false }] },
  { kind: "words", promptKey: "challenge.u.percent", choices: [{ text: "20", ok: true }, { text: "25", ok: false }, { text: "40", ok: false }] },
  { kind: "words", promptKey: "challenge.u.fraction", choices: [{ text: "9", ok: true }, { text: "6", ok: false }, { text: "8", ok: false }] },
  { kind: "words", promptKey: "challenge.u.root", choices: [{ text: "9", ok: true }, { text: "8", ok: false }, { text: "7", ok: false }] },
  { kind: "words", promptKey: "challenge.u.power", choices: [{ text: "32", ok: true }, { text: "16", ok: false }, { text: "25", ok: false }] },
  { kind: "words", promptKey: "challenge.u.area", choices: [{ text: "12", ok: true }, { text: "14", ok: false }, { text: "7", ok: false }] },
  { kind: "words", promptKey: "challenge.u.peri", choices: [{ text: "20", ok: true }, { text: "25", ok: false }, { text: "10", ok: false }] },
  { kind: "words", promptKey: "challenge.u.orbit", choices: [{ key: "challenge.u.orbit.a", ok: true }, { key: "challenge.u.orbit.b", ok: false }, { key: "challenge.u.orbit.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.moonorbit", choices: [{ key: "challenge.u.moonorbit.a", ok: true }, { key: "challenge.u.moonorbit.b", ok: false }, { key: "challenge.u.moonorbit.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.plantsout", choices: [{ key: "challenge.u.plantsout.a", ok: true }, { key: "challenge.u.plantsout.b", ok: false }, { key: "challenge.u.plantsout.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.atom", choices: [{ key: "challenge.u.atom.a", ok: true }, { key: "challenge.u.atom.b", ok: false }, { key: "challenge.u.atom.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.h2o", choices: [{ key: "challenge.u.h2o.a", ok: true }, { key: "challenge.u.h2o.b", ok: false }, { key: "challenge.u.h2o.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.bigplanet", choices: [{ key: "challenge.u.bigplanet.a", ok: true }, { key: "challenge.u.bigplanet.b", ok: false }, { key: "challenge.u.bigplanet.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.brazil", choices: [{ key: "challenge.u.brazil.a", ok: true }, { key: "challenge.u.brazil.b", ok: false }, { key: "challenge.u.brazil.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.egypt", choices: [{ key: "challenge.u.egypt.a", ok: true }, { key: "challenge.u.egypt.b", ok: false }, { key: "challenge.u.egypt.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.atlantic", choices: [{ key: "challenge.u.atlantic.a", ok: true }, { key: "challenge.u.atlantic.b", ok: false }, { key: "challenge.u.atlantic.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.soccer", choices: [{ text: "11", ok: true }, { text: "9", ok: false }, { text: "15", ok: false }] },
  { kind: "words", promptKey: "challenge.u.roman", choices: [{ text: "10", ok: true }, { text: "5", ok: false }, { text: "50", ok: false }] },
  { kind: "words", promptKey: "challenge.u.century", choices: [{ key: "challenge.u.century.a", ok: true }, { key: "challenge.u.century.b", ok: false }, { key: "challenge.u.century.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.mean", choices: [{ text: "4", ok: true }, { text: "6", ok: false }, { text: "12", ok: false }] },
  { kind: "words", promptKey: "challenge.u.verb", choices: [{ key: "challenge.u.verb.a", ok: true }, { key: "challenge.u.verb.b", ok: false }, { key: "challenge.u.verb.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.noun", choices: [{ key: "challenge.u.noun.a", ok: true }, { key: "challenge.u.noun.b", ok: false }, { key: "challenge.u.noun.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.ancient", choices: [{ key: "challenge.u.ancient.a", ok: true }, { key: "challenge.u.ancient.b", ok: false }, { key: "challenge.u.ancient.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.happy", choices: [{ key: "challenge.u.happy.a", ok: true }, { key: "challenge.u.happy.b", ok: false }, { key: "challenge.u.happy.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.everest", choices: [{ key: "challenge.u.everest.a", ok: true }, { key: "challenge.u.everest.b", ok: false }, { key: "challenge.u.everest.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.even", choices: [{ text: "14", ok: true }, { text: "21", ok: false }, { text: "9", ok: false }] },
  { kind: "words", promptKey: "challenge.u.straight", choices: [{ text: "180", ok: true }, { text: "90", ok: false }, { text: "360", ok: false }] },
  { kind: "words", promptKey: "challenge.u.turn", choices: [{ text: "360", ok: true }, { text: "180", ok: false }, { text: "90", ok: false }] },
  { kind: "words", promptKey: "challenge.u.cube6", choices: [{ text: "6", ok: true }, { text: "4", ok: false }, { text: "8", ok: false }] },
  { kind: "words", promptKey: "challenge.u.cube12", choices: [{ text: "12", ok: true }, { text: "8", ok: false }, { text: "6", ok: false }] },
  { kind: "words", promptKey: "challenge.u.median", choices: [{ text: "5", ok: true }, { text: "9", ok: false }, { text: "3", ok: false }] },
  { kind: "words", promptKey: "challenge.u.sq12", choices: [{ text: "12", ok: true }, { text: "14", ok: false }, { text: "16", ok: false }] },
  { kind: "words", promptKey: "challenge.u.sq64", choices: [{ text: "8", ok: true }, { text: "6", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.u.pow6", choices: [{ text: "64", ok: true }, { text: "32", ok: false }, { text: "36", ok: false }] },
  { kind: "words", promptKey: "challenge.u.cubed", choices: [{ text: "27", ok: true }, { text: "9", ok: false }, { text: "18", ok: false }] },
  { kind: "words", promptKey: "challenge.u.pct10", choices: [{ text: "25", ok: true }, { text: "20", ok: false }, { text: "50", ok: false }] },
  { kind: "words", promptKey: "challenge.u.frac25", choices: [{ text: "8", ok: true }, { text: "10", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.u.pct20", choices: [{ text: "10", ok: true }, { text: "20", ok: false }, { text: "5", ok: false }] },
  { kind: "words", promptKey: "challenge.u.mean2", choices: [{ text: "15", ok: true }, { text: "12", ok: false }, { text: "30", ok: false }] },
  { kind: "words", promptKey: "challenge.u.roman5", choices: [{ text: "5", ok: true }, { text: "10", ok: false }, { text: "50", ok: false }] },
  { kind: "words", promptKey: "challenge.u.roman50", choices: [{ text: "50", ok: true }, { text: "100", ok: false }, { text: "5", ok: false }] },
  { kind: "words", promptKey: "challenge.u.roman100", choices: [{ text: "100", ok: true }, { text: "50", ok: false }, { text: "500", ok: false }] },
  { kind: "words", promptKey: "challenge.u.abs", choices: [{ text: "7", ok: true }, { text: "14", ok: false }, { text: "0", ok: false }] },
  { kind: "words", promptKey: "challenge.u.negpos", choices: [{ key: "challenge.u.negpos.a", ok: true }, { key: "challenge.u.negpos.b", ok: false }, { key: "challenge.u.negpos.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.dec", choices: [{ text: "0.6", ok: true }, { text: "0.35", ok: false }, { text: "0.8", ok: false }] },
  { kind: "words", promptKey: "challenge.u.rectperi", choices: [{ text: "16", ok: true }, { text: "12", ok: false }, { text: "8", ok: false }] },
  { kind: "words", promptKey: "challenge.u.triarea", choices: [{ text: "12", ok: true }, { text: "24", ok: false }, { text: "10", ok: false }] },
  { kind: "words", promptKey: "challenge.u.tokyo", choices: [{ key: "challenge.u.tokyo.a", ok: true }, { key: "challenge.u.tokyo.b", ok: false }, { key: "challenge.u.tokyo.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.ottawa", choices: [{ key: "challenge.u.ottawa.a", ok: true }, { key: "challenge.u.ottawa.b", ok: false }, { key: "challenge.u.ottawa.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.paris", choices: [{ key: "challenge.u.paris.a", ok: true }, { key: "challenge.u.paris.b", ok: false }, { key: "challenge.u.paris.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.cairo", choices: [{ key: "challenge.u.cairo.a", ok: true }, { key: "challenge.u.cairo.b", ok: false }, { key: "challenge.u.cairo.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.rome", choices: [{ key: "challenge.u.rome.a", ok: true }, { key: "challenge.u.rome.b", ok: false }, { key: "challenge.u.rome.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.sahara", choices: [{ key: "challenge.u.sahara.a", ok: true }, { key: "challenge.u.sahara.b", ok: false }, { key: "challenge.u.sahara.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.pyramids", choices: [{ key: "challenge.u.pyramids.a", ok: true }, { key: "challenge.u.pyramids.b", ok: false }, { key: "challenge.u.pyramids.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.romeo", choices: [{ key: "challenge.u.romeo.a", ok: true }, { key: "challenge.u.romeo.b", ok: false }, { key: "challenge.u.romeo.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.adj", choices: [{ key: "challenge.u.adj.a", ok: true }, { key: "challenge.u.adj.b", ok: false }, { key: "challenge.u.adj.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.pronoun", choices: [{ key: "challenge.u.pronoun.a", ok: true }, { key: "challenge.u.pronoun.b", ok: false }, { key: "challenge.u.pronoun.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.thermo", choices: [{ key: "challenge.u.thermo.a", ok: true }, { key: "challenge.u.thermo.b", ok: false }, { key: "challenge.u.thermo.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.wind", choices: [{ key: "challenge.u.wind.a", ok: true }, { key: "challenge.u.wind.b", ok: false }, { key: "challenge.u.wind.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.invert", choices: [{ key: "challenge.u.invert.a", ok: true }, { key: "challenge.u.invert.b", ok: false }, { key: "challenge.u.invert.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.insect3", choices: [{ text: "3", ok: true }, { text: "2", ok: false }, { text: "5", ok: false }] },
  { kind: "words", promptKey: "challenge.u.vacuum", choices: [{ key: "challenge.u.vacuum.a", ok: true }, { key: "challenge.u.vacuum.b", ok: false }, { key: "challenge.u.vacuum.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.magnet", choices: [{ key: "challenge.u.magnet.a", ok: true }, { key: "challenge.u.magnet.b", ok: false }, { key: "challenge.u.magnet.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.latitude", choices: [{ text: "0", ok: true }, { text: "45", ok: false }, { text: "90", ok: false }] },
  { kind: "words", promptKey: "challenge.u.prime13", choices: [{ text: "13", ok: true }, { text: "21", ok: false }, { text: "15", ok: false }] },
  { kind: "words", promptKey: "challenge.u.prime17", choices: [{ text: "17", ok: true }, { text: "27", ok: false }, { text: "33", ok: false }] },
  { kind: "words", promptKey: "challenge.u.factors", choices: [{ text: "2", ok: true }, { text: "1", ok: false }, { text: "3", ok: false }] },
  { kind: "words", promptKey: "challenge.u.speedf", choices: [{ key: "challenge.u.speedf.a", ok: true }, { key: "challenge.u.speedf.b", ok: false }, { key: "challenge.u.speedf.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.areapi", choices: [{ key: "challenge.u.areapi.a", ok: true }, { key: "challenge.u.areapi.b", ok: false }, { key: "challenge.u.areapi.c", ok: false }] },
  { kind: "words", promptKey: "challenge.u.grams2", choices: [{ text: "2000", ok: true }, { text: "200", ok: false }, { text: "20", ok: false }] },
]

var TEEN_FACTS = [
  { kind: "words", promptKey: "challenge.t.solve", choices: [{ text: "4", ok: true }, { text: "5", ok: false }, { text: "7", ok: false }] },
  { kind: "words", promptKey: "challenge.t.solve2", choices: [{ text: "6", ok: true }, { text: "5", ok: false }, { text: "9", ok: false }] },
  { kind: "words", promptKey: "challenge.t.neg", choices: [{ text: "12", ok: true }, { text: "-12", ok: false }, { text: "7", ok: false }] },
  { kind: "words", promptKey: "challenge.t.kilo", choices: [{ text: "1024", ok: true }, { text: "512", ok: false }, { text: "100", ok: false }] },
  { kind: "words", promptKey: "challenge.t.pyth", choices: [{ text: "5", ok: true }, { text: "6", ok: false }, { text: "7", ok: false }] },
  { kind: "words", promptKey: "challenge.t.speed", choices: [{ key: "challenge.t.speed.a", ok: true }, { key: "challenge.t.speed.b", ok: false }, { key: "challenge.t.speed.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.off", choices: [{ text: "30", ok: true }, { text: "25", ok: false }, { text: "15", ok: false }] },
  { kind: "words", promptKey: "challenge.t.quarter", choices: [{ text: "15", ok: true }, { text: "20", ok: false }, { text: "12", ok: false }] },
  { kind: "words", promptKey: "challenge.t.pi", choices: [{ text: "3.14", ok: true }, { text: "2.17", ok: false }, { text: "4.13", ok: false }] },
  { kind: "words", promptKey: "challenge.t.lightyear", choices: [{ key: "challenge.t.lightyear.a", ok: true }, { key: "challenge.t.lightyear.b", ok: false }, { key: "challenge.t.lightyear.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.jupiter", choices: [{ key: "challenge.t.jupiter.a", ok: true }, { key: "challenge.t.jupiter.b", ok: false }, { key: "challenge.t.jupiter.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.mercury", choices: [{ key: "challenge.t.mercury.a", ok: true }, { key: "challenge.t.mercury.b", ok: false }, { key: "challenge.t.mercury.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.bones", choices: [{ text: "206", ok: true }, { text: "106", ok: false }, { text: "320", ok: false }] },
  { kind: "words", promptKey: "challenge.t.cells", choices: [{ key: "challenge.t.cells.a", ok: true }, { key: "challenge.t.cells.b", ok: false }, { key: "challenge.t.cells.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.salt", choices: [{ key: "challenge.t.salt.a", ok: true }, { key: "challenge.t.salt.b", ok: false }, { key: "challenge.t.salt.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.gold", choices: [{ key: "challenge.t.gold.a", ok: true }, { key: "challenge.t.gold.b", ok: false }, { key: "challenge.t.gold.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.iron", choices: [{ key: "challenge.t.iron.a", ok: true }, { key: "challenge.t.iron.b", ok: false }, { key: "challenge.t.iron.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.force", choices: [{ key: "challenge.t.force.a", ok: true }, { key: "challenge.t.force.b", ok: false }, { key: "challenge.t.force.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.leap", choices: [{ key: "challenge.t.leap.a", ok: true }, { key: "challenge.t.leap.b", ok: false }, { key: "challenge.t.leap.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.binary", choices: [{ text: "10", ok: true }, { text: "8", ok: false }, { text: "12", ok: false }] },
  { kind: "words", promptKey: "challenge.t.simplify", choices: [{ key: "challenge.t.simplify.a", ok: true }, { key: "challenge.t.simplify.b", ok: false }, { key: "challenge.t.simplify.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.seq", choices: [{ text: "54", ok: true }, { text: "36", ok: false }, { text: "24", ok: false }] },
  { kind: "words", promptKey: "challenge.t.adverb", choices: [{ key: "challenge.t.adverb.a", ok: true }, { key: "challenge.t.adverb.b", ok: false }, { key: "challenge.t.adverb.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.mito", choices: [{ key: "challenge.t.mito.a", ok: true }, { key: "challenge.t.mito.b", ok: false }, { key: "challenge.t.mito.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.dna", choices: [{ key: "challenge.t.dna.a", ok: true }, { key: "challenge.t.dna.b", ok: false }, { key: "challenge.t.dna.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.gravity", choices: [{ key: "challenge.t.gravity.a", ok: true }, { key: "challenge.t.gravity.b", ok: false }, { key: "challenge.t.gravity.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.equator", choices: [{ key: "challenge.t.equator.a", ok: true }, { key: "challenge.t.equator.b", ok: false }, { key: "challenge.t.equator.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.faster", choices: [{ key: "challenge.t.faster.a", ok: true }, { key: "challenge.t.faster.b", ok: false }, { key: "challenge.t.faster.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.pct", choices: [{ text: "30", ok: true }, { text: "15", ok: false }, { text: "20", ok: false }] },
  { kind: "words", promptKey: "challenge.t.cube", choices: [{ text: "27", ok: true }, { text: "9", ok: false }, { text: "18", ok: false }] },
  { kind: "words", promptKey: "challenge.t.hamlet", choices: [{ key: "challenge.t.hamlet.a", ok: true }, { key: "challenge.t.hamlet.b", ok: false }, { key: "challenge.t.hamlet.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.renaissance", choices: [{ key: "challenge.t.renaissance.a", ok: true }, { key: "challenge.t.renaissance.b", ok: false }, { key: "challenge.t.renaissance.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.demo", choices: [{ key: "challenge.t.demo.a", ok: true }, { key: "challenge.t.demo.b", ok: false }, { key: "challenge.t.demo.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.saturn", choices: [{ key: "challenge.t.saturn.a", ok: true }, { key: "challenge.t.saturn.b", ok: false }, { key: "challenge.t.saturn.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.solve3", choices: [{ text: "4", ok: true }, { text: "3", ok: false }, { text: "5", ok: false }] },
  { kind: "words", promptKey: "challenge.t.solve4", choices: [{ text: "5", ok: true }, { text: "4", ok: false }, { text: "6", ok: false }] },
  { kind: "words", promptKey: "challenge.t.slope", choices: [{ key: "challenge.t.slope.a", ok: true }, { key: "challenge.t.slope.b", ok: false }, { key: "challenge.t.slope.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.horiz", choices: [{ text: "0", ok: true }, { text: "1", ok: false }, { text: "2", ok: false }] },
  { kind: "words", promptKey: "challenge.t.vert", choices: [{ key: "challenge.t.vert.a", ok: true }, { text: "0", ok: false }, { text: "1", ok: false }] },
  { kind: "words", promptKey: "challenge.t.pyth2", choices: [{ text: "13", ok: true }, { text: "17", ok: false }, { text: "15", ok: false }] },
  { kind: "words", promptKey: "challenge.t.interest", choices: [{ text: "20", ok: true }, { text: "10", ok: false }, { text: "40", ok: false }] },
  { kind: "words", promptKey: "challenge.t.sci", choices: [{ text: "3", ok: true }, { text: "2", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.t.sq15", choices: [{ text: "225", ok: true }, { text: "150", ok: false }, { text: "250", ok: false }] },
  { kind: "words", promptKey: "challenge.t.root196", choices: [{ text: "14", ok: true }, { text: "16", ok: false }, { text: "12", ok: false }] },
  { kind: "words", promptKey: "challenge.t.pow8", choices: [{ text: "256", ok: true }, { text: "128", ok: false }, { text: "64", ok: false }] },
  { kind: "words", promptKey: "challenge.t.bin13", choices: [{ text: "13", ok: true }, { text: "11", ok: false }, { text: "15", ok: false }] },
  { kind: "words", promptKey: "challenge.t.hex", choices: [{ key: "challenge.t.hex.a", ok: true }, { key: "challenge.t.hex.b", ok: false }, { key: "challenge.t.hex.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.co2", choices: [{ key: "challenge.t.co2.a", ok: true }, { key: "challenge.t.co2.b", ok: false }, { key: "challenge.t.co2.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.sodium", choices: [{ key: "challenge.t.sodium.a", ok: true }, { key: "challenge.t.sodium.b", ok: false }, { key: "challenge.t.sodium.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.silver", choices: [{ key: "challenge.t.silver.a", ok: true }, { key: "challenge.t.silver.b", ok: false }, { key: "challenge.t.silver.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.carbon", choices: [{ text: "6", ok: true }, { text: "8", ok: false }, { text: "12", ok: false }] },
  { kind: "words", promptKey: "challenge.t.green", choices: [{ key: "challenge.t.green.a", ok: true }, { key: "challenge.t.green.b", ok: false }, { key: "challenge.t.green.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.chromo", choices: [{ text: "46", ok: true }, { text: "23", ok: false }, { text: "92", ok: false }] },
  { kind: "words", promptKey: "challenge.t.white", choices: [{ key: "challenge.t.white.a", ok: true }, { key: "challenge.t.white.b", ok: false }, { key: "challenge.t.white.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.newton", choices: [{ key: "challenge.t.newton.a", ok: true }, { key: "challenge.t.newton.b", ok: false }, { key: "challenge.t.newton.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.amp", choices: [{ key: "challenge.t.amp.a", ok: true }, { key: "challenge.t.amp.b", ok: false }, { key: "challenge.t.amp.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.ohm", choices: [{ key: "challenge.t.ohm.a", ok: true }, { key: "challenge.t.ohm.b", ok: false }, { key: "challenge.t.ohm.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.gnum", choices: [{ text: "9.8", ok: true }, { text: "1.6", ok: false }, { text: "3.1", ok: false }] },
  { kind: "words", promptKey: "challenge.t.vector", choices: [{ key: "challenge.t.vector.a", ok: true }, { key: "challenge.t.vector.b", ok: false }, { key: "challenge.t.vector.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.circlearea", choices: [{ key: "challenge.t.circlearea.a", ok: true }, { key: "challenge.t.circlearea.b", ok: false }, { key: "challenge.t.circlearea.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.prob", choices: [{ key: "challenge.t.prob.a", ok: true }, { key: "challenge.t.prob.b", ok: false }, { key: "challenge.t.prob.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.hoursec", choices: [{ text: "3600", ok: true }, { text: "60", ok: false }, { text: "360", ok: false }] },
  { kind: "words", promptKey: "challenge.t.tax", choices: [{ text: "8", ok: true }, { text: "10", ok: false }, { text: "18", ok: false }] },
  { kind: "words", promptKey: "challenge.t.pct12", choices: [{ text: "6", ok: true }, { text: "12", ok: false }, { text: "5", ok: false }] },
  { kind: "words", promptKey: "challenge.t.their", choices: [{ key: "challenge.t.their.a", ok: true }, { key: "challenge.t.their.b", ok: false }, { key: "challenge.t.their.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.orwell", choices: [{ key: "challenge.t.orwell.a", ok: true }, { key: "challenge.t.orwell.b", ok: false }, { key: "challenge.t.orwell.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.average", choices: [{ key: "challenge.t.average.a", ok: true }, { key: "challenge.t.average.b", ok: false }, { key: "challenge.t.average.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.median2", choices: [{ text: "8", ok: true }, { text: "3", ok: false }, { text: "9", ok: false }] },
  { kind: "words", promptKey: "challenge.t.uv", choices: [{ key: "challenge.t.uv.a", ok: true }, { key: "challenge.t.uv.b", ok: false }, { key: "challenge.t.uv.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.demand", choices: [{ key: "challenge.t.demand.a", ok: true }, { key: "challenge.t.demand.b", ok: false }, { key: "challenge.t.demand.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.oxygen", choices: [{ key: "challenge.t.oxygen.a", ok: true }, { key: "challenge.t.oxygen.b", ok: false }, { key: "challenge.t.oxygen.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.accel", choices: [{ key: "challenge.t.accel.a", ok: true }, { key: "challenge.t.accel.b", ok: false }, { key: "challenge.t.accel.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.density", choices: [{ key: "challenge.t.density.a", ok: true }, { key: "challenge.t.density.b", ok: false }, { key: "challenge.t.density.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.prime2", choices: [{ text: "2", ok: true }, { text: "1", ok: false }, { text: "4", ok: false }] },
  { kind: "words", promptKey: "challenge.t.supp", choices: [{ key: "challenge.t.supp.a", ok: true }, { key: "challenge.t.supp.b", ok: false }, { key: "challenge.t.supp.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.comp", choices: [{ key: "challenge.t.comp.a", ok: true }, { key: "challenge.t.comp.b", ok: false }, { key: "challenge.t.comp.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.macbeth", choices: [{ key: "challenge.t.macbeth.a", ok: true }, { key: "challenge.t.macbeth.b", ok: false }, { key: "challenge.t.macbeth.c", ok: false }] },
  { kind: "words", promptKey: "challenge.t.protons", choices: [{ key: "challenge.t.protons.a", ok: true }, { key: "challenge.t.protons.b", ok: false }, { key: "challenge.t.protons.c", ok: false }] },
]

function adds(lo, hi) {
  var out = []
  for (var a = lo; a <= hi; a++) {
    for (var b = a; b <= hi; b++) out.push(addQ(a, b))
  }
  return out
}

function subs(maxTotal, maxTake) {
  var out = []
  for (var total = 2; total <= maxTotal; total++) {
    for (var take = 1; take <= maxTake && take < total; take++) out.push(subQ(total, take))
  }
  return out
}

function timesRange(lo, hi) {
  var out = []
  for (var a = lo; a <= hi; a++) {
    for (var b = a; b <= hi; b++) out.push(timesQ(a, b))
  }
  return out
}

function timesGrid(left, right) {
  var out = []
  for (var i = 0; i < left.length; i++) {
    for (var j = 0; j < right.length; j++) out.push(timesQ(left[i], right[j]))
  }
  return out
}

function divGrid(divisors, quots) {
  var out = []
  for (var i = 0; i < divisors.length; i++) {
    for (var j = 0; j < quots.length; j++) {
      var d = divisors[i]
      var q = quots[j]
      out.push(divQ(d * q, d))
    }
  }
  return out
}

function listed(kind, pairs) {
  var out = []
  for (var i = 0; i < pairs.length; i++) {
    if (kind === "add") out.push(addQ(pairs[i][0], pairs[i][1]))
    else out.push(subQ(pairs[i][0], pairs[i][1]))
  }
  return out
}

var VISUAL = visualBank()
var EARLY = weave(EARLY_FACTS, [adds(1, 9), subs(12, 5)])
var MID = weave(MID_FACTS, [
  timesRange(2, 9).concat(timesGrid([10], [2, 3, 4, 5, 6, 7, 8, 9])),
  listed("add", [[15, 17], [24, 18], [36, 27], [48, 19], [23, 29], [40, 35], [18, 46], [27, 38], [16, 25], [33, 29], [42, 18], [55, 17]]),
  listed("sub", [[50, 17], [80, 26], [63, 28], [90, 45], [41, 18], [70, 33], [100, 42], [55, 19], [64, 27], [72, 15], [81, 36], [93, 28]])
])
var UPPER = weave(UPPER_FACTS, [
  timesGrid([6, 7, 8, 9, 11, 12], [6, 7, 8, 9]),
  divGrid([4, 6, 7, 8, 9, 12], [6, 7, 8, 9]),
  listed("add", [[38, 27], [46, 35], [58, 17], [64, 29], [73, 18], [85, 16], [19, 47], [26, 58]]),
  listed("sub", [[80, 37], [91, 46], [100, 28], [73, 19], [64, 27], [50, 18], [120, 45], [200, 80]])
])
var TEEN = weave(TEEN_FACTS, [
  timesGrid([12, 13, 14, 15, 16, 18, 24, 25], [4, 6, 7, 8]),
  divGrid([6, 7, 8, 9, 11, 12, 13, 14, 15], [6, 8, 9, 12]),
  listed("add", [[128, 64], [275, 125], [348, 127], [460, 275], [199, 86], [640, 180]]),
  listed("sub", [[250, 75], [1000, 375], [500, 125], [360, 145], [800, 275], [420, 165]])
])

function bankFor(age) {
  if (age <= 5) return VISUAL
  if (age <= 7) return EARLY
  if (age <= 10) return MID
  if (age <= 13) return UPPER
  return TEEN
}

function question(age, index) {
  var years = clampAge(age)
  var bank = bankFor(years)
  var n = Math.abs(Math.round(Number(index) || 0))
  var item = bank[n % bank.length]
  return {
    kind: item.kind,
    count: item.count,
    promptShape: item.promptShape,
    promptColor: item.promptColor,
    promptKey: item.promptKey,
    a: item.a,
    b: item.b,
    choices: place(n, item.choices)
  }
}
