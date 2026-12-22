// Pure match rules: each delivery is derived from the previous one, so a restart resumes from the DB.
const TEAMS = [
  ['Mumbai Mariners', ['A Rao','K Iyer','S Gill','R Nair','H Shah','V Sen','M Das','J Khan','P Roy','T Bose','N Pal']],
  ['Delhi Dynamos', ['D Malik','Y Verma','I Singh','B Joshi','C Menon','F Ali','G Reddy','L Dutt','O Jain','U Kaul','Z Mirza']]
];
const pick = r => r < .32 ? 0 : r < .66 ? 1 : r < .74 ? 2 : r < .75 ? 3 : r < .85 ? 4 : r < .90 ? 6 : r < .95 ? 'W' : r < .98 ? 'wd' : 'nb';

export function nextBall(p, rand = Math.random) {
  if (!p || p.inningsEnd) {
    const second = p?.innings === 1;
    p = { seq: p?.seq ?? 0, game: second ? p.game : (p?.game ?? 0) + 1, innings: second ? 2 : 1,
      target: second ? p.total + 1 : null, total: 0, wickets: 0, legalBalls: 0, overRuns: 0,
      striker: 0, partner: 1, nextBat: 2, overEnd: false };
  }
  const bat = TEAMS[p.innings - 1], field = TEAMS[2 - p.innings];
  const over = Math.floor(p.legalBalls / 6) + 1;          // 1-based
  const o = pick(rand());
  const extra = o === 'wd' || o === 'nb' ? o : null;
  const wicket = o === 'W';
  const runs = typeof o === 'number' ? o : 0;
  const extraRuns = extra ? 1 : 0;
  const legalBalls = p.legalBalls + (extra ? 0 : 1);
  const total = p.total + runs + extraRuns;
  const wickets = p.wickets + (wicket ? 1 : 0);
  const inningsEnd = legalBalls === 120 || wickets === 10 || (p.target !== null && total >= p.target);
  const overDone = !extra && legalBalls % 6 === 0;
  let { striker, partner, nextBat } = p;
  const batter = bat[1][striker], bowler = field[1][10 - ((over - 1) % 5)];
  if (wicket) striker = nextBat++;
  if (runs % 2 !== (overDone ? 1 : 0)) [striker, partner] = [partner, striker];
  return { type: 'ball', seq: p.seq + 1, game: p.game, innings: p.innings, team: bat[0], over,
    ball: (p.legalBalls % 6) + 1, batter, bowler, runs, extra, extraRuns, wicket, total, wickets,
    legalBalls, overs: `${Math.floor(legalBalls / 6)}.${legalBalls % 6}`,
    runRate: legalBalls ? +(total * 6 / legalBalls).toFixed(2) : 0, target: p.target,
    overRuns: (p.overEnd ? 0 : p.overRuns) + runs + extraRuns,
    overEnd: overDone || inningsEnd, inningsEnd, striker, partner, nextBat };
}

export const bucketOf = r => r <= 5 ? '0-5' : r <= 10 ? '6-10' : '11+';
export function score(pred, runs) {
  const b = ['0-5', '6-10', '11+'];
  const d = Math.abs(b.indexOf(pred) - b.indexOf(bucketOf(runs)));
  return d === 0 ? 10 : d === 1 ? 3 : 0;
}
export const template = b => `${b.bowler} to ${b.batter}: ` +
  (b.wicket ? 'OUT!' : b.extra === 'wd' ? 'wide.' : b.extra === 'nb' ? 'no ball.' :
   b.runs === 0 ? 'dot ball.' : `${b.runs} run${b.runs > 1 ? 's' : ''}.`);
