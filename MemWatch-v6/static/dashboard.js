'use strict';
const $ = id => document.getElementById(id);
const labels = {total:'전체', code:'코드', heap:'힙', stack:'스택', anon:'익명', other:'기타'};
const levels = {ok:'정상', warning:'주의', danger:'위험', unknown:'미확인', info:'정보'};
const hashes = {match:'일치', mismatch:'불일치', unknown:'미확인'};
const precise = kib => kib < 10 ? kib + ' KiB' : fmt(kib) + ' MiB';
const fmt = value => value == null ? '—' : (value / 1024).toFixed(2);
const clock = ts => new Date(ts * 1000).toTimeString().slice(0,8);
const date = ts => new Date(ts * 1000).toLocaleDateString('ko-KR') + ' ' + clock(ts);
const text = (id, value) => {
  if ($(id).textContent !== value) $(id).textContent = value;
};
function element(tag, value, cls) {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (cls) node.className = cls;
  return node;
}
function notice(msg) {
  text('notice', msg);
  $('notice').hidden = !msg;
}
let state, busy = false, refreshing = false, online = false, generation = 0;
let pending, message = '', lastEvents = '', browsing = false, olderThan = 0;
let query = '', level = '', eventVersion = 0;
const logPage = () => location.hash === '#events';
const reviewHint = '평소 동작만 측정했다면 저장하세요. 의심스러운 동작이 있었다면 다시 측정하세요.';
const isLive = s => ['watching','frozen'].includes(s.phase);
function duration(seconds) {
  const n = Math.ceil(seconds);
  return n < 60 ? n + '초' : Math.floor(n / 60) + '분 ' + n % 60 + '초';
}
function hashName(h) {
  if (h?.retry) return '재검사 예정';
  if (h?.result === 'unknown' && h.consecutive_unverified >= 3) return '검증 불가';
  return hashes[h?.result] || '검사 대기';
}
function isViewer(target) {
  return target.id === 'viewer' || target.id === 'viewer_demo';
}
function plan(s) {
  const {phase, settings:cfg, calibration:c, target, bounds, hash:h} = s;
  const count = cfg.runs * cfg.samples_per_run;
  const seconds = cfg.runs * (cfg.settle_seconds + (cfg.samples_per_run - 1) * cfg.rss_seconds + 1 + cfg.samples_per_run * 0.1);
  const exercise = isViewer(target) ? '예제 이미지를 열고 확대·축소해요.' : '깃발 표시, 칸 열기, 새 게임을 반복해요.';
  const issues = Object.values(s.issues);
  const danger = issues.some(i => i.level === 'danger');
  const pid = s.pid ? 'PID ' + s.pid + (s.started ? '  ·  ' + clock(s.started) + ' 시작' : '') : '';
  const setup = s.can_practice ? 'guided' : 'calibrate_manual';
  let title, guide, act, label, badge, tone = 'info', meta = pid;
  if (phase === 'starting') {
    badge = '실행 중';
    title = target.label + ' 준비 중';
    guide = '프로그램이 열릴 때까지 잠시 기다려 주세요.';
  } else if (c) {
    badge = c.guided ? '자동 측정 중' : c.manual ? '직접 측정 중' : '고정 표본 측정 중';
    title = c.guided ? (isViewer(target) ? '뷰어를 자동으로 측정하고 있어요' : '지뢰찾기를 자동으로 진행하고 있어요')
      : isViewer(target) ? '직접 이미지를 열어 보세요' : s.can_practice ? '직접 게임을 플레이하세요' : '앱을 평소처럼 사용하세요';
    guide = c.guided ? exercise + ' 앱이 다시 열려도 기다려 주세요.' :
      target.exercise + (c.manual ? '' : ' 표본 수집이 끝나면 자동으로 넘어가요.');
    if (c.manual) {
      act = 'finish_run';
      const remaining = cfg.samples_per_run - c.n;
      label = c.run === cfg.runs ? '결과 확인' : '다음 회차 시작';
      if (remaining > 0) label += ' · ' + remaining + '개 더 필요';
      else guide = c.run === cfg.runs ? '평소 작업을 마쳤다면 결과를 확인하세요.' :
        '최소 표본을 모았어요. 다음 회차를 시작하면 앱이 다시 열립니다.';
    }
  } else if (phase === 'review') {
    badge = '측정 완료';
    meta = cfg.runs + '회 실행 · 표본 ' + s.candidate_samples + '개';
    title = '측정 완료 · 정상 기준으로 저장할까요?';
    guide = '전체 메모리 ' + fmt(s.candidate.total.min) + ' ~ ' + fmt(s.candidate.total.max) + ' MiB\n' +
      (bounds ? '저장하면 기존 기준이 교체됩니다. ' : '') + reviewHint;
    act = 'save_watch';
    label = '저장하고 감시 시작';
  } else if (phase === 'idle' || phase === 'ready') {
    if (bounds) {
      badge = phase === 'idle' ? '저장된 기준' : '감시 대기';
      meta = date(s.base_time) + ' · 표본 ' + s.base_samples + '개';
      title = '저장한 기준으로 감시할 수 있어요';
      guide = phase === 'idle' ? '앱을 실행하고 바로 감시해요. 앱을 업데이트했다면 먼저 정상 기준을 다시 측정하세요.' :
        '앱은 실행 중이에요. 감시를 시작하면 메모리와 코드를 다시 확인합니다.';
      act = phase === 'idle' ? 'launch_watch' : 'start';
      label = phase === 'idle' ? '실행하고 감시 시작' : '감시 시작';
    } else {
      badge = '첫 설정';
      meta = cfg.runs + '회 실행 · ' + (s.can_practice ? '약 ' + duration(seconds) : '최소 ' + count + '개 표본');
      title = '정상 동작부터 측정해요';
      guide = s.can_practice ? (isViewer(target) ? '뷰어가 예제 이미지를 자동으로 열고 확대해요.' : '지뢰찾기가 스스로 칸을 열고 깃발을 꽂아요.') +
        '\n측정이 끝나면 결과를 확인하고 저장해 주세요.' :
        '측정을 시작한 뒤 앱을 평소처럼 사용하세요. 각 회차를 마칠 때 직접 완료 버튼을 누르세요.';
      act = setup;
      label = s.can_practice ? '자동 측정 시작' : '직접 측정 시작';
    }
  } else if (phase === 'frozen') {
    const mismatch = s.freeze_reason === '코드 해시 불일치';
    const verified = h?.result === 'match';
    badge = '대상 동결';
    title = mismatch ? (verified ? '코드 일치 확인 · 앱은 정지 중이에요' : '코드 불일치로 앱을 멈췄어요') :
      '직접 앱을 일시 정지했어요';
    guide = '동결된 앱은 클릭해도 반응하지 않아요. 대시보드에서 재개하세요.';
    if (mismatch && !verified) {
      guide = s.demo ? '직접 변조한 시연이라면 강제 재개 후 10초 안에 시연 도구에서 복원을 누르세요.' :
        '코드를 다시 확인해 일치할 때만 일반 재개됩니다. 원인을 모르면 앱을 종료하세요.';
    }
    tone = mismatch && !verified ? 'danger' : 'warning';
    act = 'resume';
    label = mismatch && !verified ? '재검사 후 일반 재개' : '일반 재개';
  } else if (phase === 'watching') {
    badge = '감시 중';
    if (s.restore_seconds > 0) {
      tone = h?.result === 'mismatch' ? 'danger' : 'warning';
      badge = '강제 재개';
      title = h?.result === 'mismatch' ? '지금 시연 도구에서 복원을 누르세요' : '재검사를 기다리고 있어요';
      guide = '복원 후 지금 검사를 누르세요. 재검사에서 코드가 다르면 다시 동결됩니다.';
    } else if (h?.result === 'mismatch') {
      tone = 'danger';
      title = '코드 불일치 · 앱 실행 중';
      guide = '대상 동결 여부를 확인하고 앱을 종료하세요.';
    } else if (danger) {
      tone = 'danger';
      const risks = Object.keys(s.issues).filter(key => s.issues[key].level === 'danger');
      title = risks.length === 1 ? labels[risks[0]] + ' 메모리가 위험 경계를 넘었어요' : '여러 메모리 영역이 위험 경계를 넘었어요';
      guide = s.demo ? '추가한 메모리를 해제하고 아래 코드 검사 결과를 확인하세요.' :
        '위험에 진입하면 즉시 코드를 검사해요. 사용량을 줄이거나 앱을 동결해 원인을 확인하세요.';
    } else if (s.rss_error || !s.rss || h?.result !== 'match') {
      tone = 'unknown';
      title = s.rss_error || !s.rss ? '메모리 측정값을 확인할 수 없어요' : '코드 확인이 필요해요';
      guide = s.rss_error || (h?.retry ? '자동으로 다시 검사하고 있어요.' : '검사 범위와 읽기 오류를 확인하세요.');
    } else if (issues.length) {
      tone = 'warning';
      const area = issues.length === 1 ? labels[Object.keys(s.issues)[0]] + ' ' : '';
      title = s.allowed ? '이번 메모리 경고를 허용했어요' : area + '메모리 사용량이 평소보다 높아요';
      guide = s.allowed ? '정상 기준과 위험 경계는 유지돼요. 경고 영역이나 단계가 바뀌면 허용이 끝납니다.' :
        '예상한 작업이라면 이번 경고를 허용할 수 있어요. 허용 전에 코드를 다시 검사합니다.';
    } else {
      tone = 'ok';
      title = '정상적으로 감시하고 있어요';
      guide = s.demo ? (isViewer(target) ? '예제를 열어 확대·축소해 보세요.' : '이제 직접 플레이할 수 있어요.') +
        ' 메모리와 코드가 모두 정상이에요.' :
        '모든 메모리 영역이 안정 범위에 있고, 마지막 코드 검사 결과가 일치합니다.';
    }
  }
  return {title, guide, act, label, badge, tone, meta, issues, danger, seconds, count};
}

function render(s) {
  const changed = state?.profile !== s.profile, newPhase = changed || state?.phase !== s.phase;
  if (state?.pid !== s.pid) {
    $('map-view').open = false;
    text('map-rows','');
  }
  if (changed) {
    resetEvents();
    text('demo-heading', isViewer(s.target) ? '이미지 뷰어에서 시연해 보기' : '지뢰찾기에서 시연해 보기');
    text('demo-normal', isViewer(s.target)
      ? '예제를 열고 확대, 축소, 원본을 차례로 눌러 보세요. 닫기를 눌러도 감시는 유지돼요.'
      : '게임판에서 칸을 열고 오른쪽 클릭으로 깃발을 표시하세요. 새 게임을 시작해도 감시가 유지돼요.');
    $('hash-details').open = false;
    $('recent-list').replaceChildren();
  }
  state = s;
  const phase = s.phase, live = isLive(s), c = s.calibration, p = plan(s);
  const select = $('target-select');
  if (select.dataset.catalog !== JSON.stringify(s.targets)) {
    select.dataset.catalog = JSON.stringify(s.targets);
    select.replaceChildren(...s.targets.map(t => new Option(t.label,t.id)));
  }
  select.value = s.target.id;
  select.disabled = busy || !online || phase !== 'idle';
  $('hero').dataset.tone = p.tone;
  const step = live ? 3 : s.candidate ? 2 : 1;
  $('pathway').hidden = !c && !s.candidate && !(live && p.tone === 'ok');
  Array.from($('pathway').children).forEach((el,index) => {
    el.className = index+1 < step ? 'complete' : index+1 === step ? 'current' : '';
    el.querySelector('span').textContent = index+1 < step ? '✓' : index+1;
  });
  $('hero').classList.toggle('expanded',live || !!c || !!s.candidate);
  $('countdown').hidden = !s.restore_seconds;
  $('restore-progress').value = s.restore_seconds;
  text('time-left','재검사까지 ' + s.restore_seconds + '초');
  $('walkthrough').hidden = !(s.demo && live);
  if (!live) $('walkthrough').open = false;
  $('overview').dataset.phase = phase;
  $('hero').querySelector('img').hidden = live || !!c || !!s.candidate;
  text('phase',p.badge);
  text('headline',p.title);
  text('guide',p.guide);
  text('meta',p.meta);
  $('warnings').hidden = !live || !p.issues.length;
  $('warnings').replaceChildren(...Object.entries(s.issues).map(([key,i]) =>
    element('li',labels[key] + ' ' + levels[i.level] + ' · ' + fmt(i.current) + ' MiB (' +
      levels[i.level] + ' 경계보다 ' + precise(i.current - (i.level === 'danger' ? i.danger : i.limit)) + ' 초과)')));
  $('how').hidden = !!s.bounds || !['idle','ready'].includes(phase);
  text('step-hint',s.can_practice ? '예제 동작을 자동으로 반복해요.' : '평소 작업을 직접 수행해요.');
  $('progress-box').hidden = !c;
  if (c) {
    const cfg = s.settings;
    const done = c.manual ? (c.run - 1) * cfg.samples_per_run + Math.min(c.n,cfg.samples_per_run) : c.count;
    $('progress').max = p.count;
    $('progress').value = done;
    text('run', c.run + ' / ' + cfg.runs + '회차');
    text('count',c.manual ? '이번 회차 ' + c.n + '개 · 최소 ' + cfg.samples_per_run + '개' : '표본 ' + done + ' / ' + p.count + '개');
    text('activity', c.manual && c.n >= cfg.samples_per_run ? '최소 표본 수집 완료' : c.activity ? '최근 표본 · ' + c.activity : (c.n ? '메모리 표본 수집 중' : '앱 준비 중'));
    const eta = (p.count-done) * (cfg.rss_seconds + (c.guided ? 0.1 : 0)) +
      (cfg.runs-c.run) * cfg.settle_seconds;
    text('eta', c.manual ? '누적 ' + c.count + '개' : '약 ' + duration(eta) + ' 남음');
  }
  const main = $('main-action');
  main.hidden = !p.act;
  main.dataset.act = p.act || '';
  main.querySelector('span').textContent = p.label || '';
  const visible = {
    approve:phase === 'watching' && p.issues.length && !p.danger && !s.rss_error && !s.allowed && s.hash?.result !== 'mismatch',
    freeze:phase === 'watching', force_resume:phase === 'frozen', stop:phase === 'watching',
    save:phase === 'review', close:!!s.pid, hash:live, launch:phase === 'idle', guided:s.can_practice,
    calibrate:true, calibrate_manual:true
  };
  document.querySelectorAll('[data-act]').forEach(b => {
    if (b !== main) b.hidden = !visible[b.dataset.act];
    b.disabled = busy || !online;
  });
  if (c?.manual && c.n < s.settings.samples_per_run) main.disabled = true;
  text('close',c ? '측정 취소' : '대상 종료');
  $('options').hidden = !['idle','ready','review'].includes(phase);
  $('options').disabled = busy || !online;
  $('options').querySelector('span').textContent = s.bounds || s.candidate ? '다시 측정' : '측정 옵션';
  text('choice-note',s.settings.runs + '회 새로 실행합니다. 회차마다 최소 ' + s.settings.samples_per_run + '개를 수집합니다.');
  $('metrics').hidden = !live && !c;
  $('details').hidden = !s.candidate && !s.bounds && !s.pid;
  $('map-view').hidden = !s.pid;
  if (newPhase) $('regions').open = !!s.candidate;
  if (newPhase && ['frozen','review'].includes(phase) && !logPage()) window.scrollTo(0,0);
  renderMemory(s);
  renderIntegrity(s);
  renderTable(s);
  text('interval','Linux · 메모리 ' + s.settings.rss_seconds + '초마다 · 코드 ' + s.settings.hash_seconds + '초마다 검사');
  text('updated','마지막 수신 ' + clock(Date.now()/1000));
  text('back','← ' + p.badge + ' · ' + p.title);
  $('back').className = p.tone;
  notice(message || s.failure || '');
  route(false);
}

// Keep one fixed row per region. The server classifies in KiB before display rounding.
const meters = new Map([['total', {
  reading: $('rss-reading'), track: $('scale'), status: $('rss-level'),
  warning: $('warn-limit'), danger: $('danger-limit')
}]]);
for (const [key, label] of Object.entries(labels)) {
  if (key === 'total') continue;
  const row = element('tr'), name = element('th',label);
  name.scope = 'row';
  const reading = element('td'), warning = element('td'), danger = element('td');
  const track = element('div',null,'rss-track neutral'), status = element('span');
  track.setAttribute('aria-hidden','true');
  const graph = element('td'), badge = element('td');
  graph.append(track);
  badge.append(status);
  row.append(name,reading,graph,warning,danger,badge);
  $('region-bars').append(row);
  meters.set(key,{reading,track,status,warning,danger});
}

function renderMemory(s) {
  const live = isLive(s);
  for (const [key,m] of meters) {
    const b = live ? s.bounds?.[key] : null;
    const value = s.rss_error ? null : s.rss?.[key];
    const known = !!b && value != null;
    const level = known ? s.issues[key]?.level || 'ok' : 'info';
    const total = key === 'total';
    m.reading.textContent = fmt(value);
    m.status.className = 'pill ' + level;
    m.status.textContent = s.calibration ? '측정 중' : !known ? '미확인' : level === 'ok' ? '안정' : levels[level];
    m.warning.textContent = (total ? '주의 > ' : '') + fmt(b?.limit);
    m.danger.textContent = (total ? '위험 > ' : '') + fmt(b?.danger);
    if (total) $('legend').hidden = !b;
    m.track.classList.toggle('neutral',!known);
    if (!known) continue;
    const max = Math.max(b.danger * 1.15,value * 1.05);
    for (const [name,n] of Object.entries({safe:b.limit,warn:b.danger,now:value})) {
      m.track.style.setProperty('--'+name,(n*100/max)+'%');
    }
  }
  text('rss-note',s.rss_error ? '메모리 측정값을 확인할 수 없어요.' :
    s.phase === 'frozen' ? '동결 직전 마지막 측정값' :
    s.calibration ? '측정이 끝나면 영역별 경계를 계산해요.' : '다섯 영역의 합계 · 검은 선은 현재 사용량');
}
function describeHash(h) {
  const changes = h.changes || [];
  if (changes.length) {
    const name = changes[0].region.split(' | ')[0].split('/').pop();
    return name + (changes.length > 1 ? ' 외 ' + (changes.length-1) + '개' : '') + '의 코드가 정상 기준과 달라요.';
  }
  if (h.result === 'match') return '검사한 실행 코드가 저장된 기준과 일치해요. 제외한 영역과 일반 데이터는 검사 범위 밖입니다.';
  if (h.errors?.length) return '읽지 못한 실행 코드가 있어요. 아래 기술 정보에서 오류를 확인하세요.';
  return '실행 영역이 추가되거나 사라져 일치를 확인할 수 없어요.';
}
function renderIntegrity(s) {
  const h = s.hash;
  text('hash-status', s.calibration ? '기준 수집 중' : hashName(h));
  $('hash-status').className = {match:'ok',mismatch:'danger',unknown:'warning'}[h?.result] || '';
  text('hash-summary',h ? h.checked + '개 검사 · ' + h.excluded.length + '개 제외 · ' + clock(h.ts) + ' ' + h.reason :
    '파일 기반 실행 코드의 SHA-256 지문을 비교합니다.');
  $('hash-details').hidden = !h;
  text('next-check', s.phase === 'frozen' ? '동결 중 · 수동 검사 가능' :
    s.next_check != null ? '다음 코드 검사까지 ' + s.next_check + '초' : '');
  text('hash-explanation',h ? describeHash(h) : '');
  text('hash-detail',h ? JSON.stringify({불일치:h.changes,추가:h.added,누락:h.missing,읽기오류:h.errors,범위밖:h.excluded},null,2) : '');
}
function renderTable(s) {
  const b = s.candidate || s.bounds;
  const current = isLive(s) || !!s.calibration;
  text('regions-title',s.candidate ? '이번 측정 결과' : '영역별 메모리와 정상 기준');
  text('base-meta', s.candidate ? '이번에 수집한 표본 ' + s.candidate_samples + '개 · 저장 전' : s.bounds ?
    '저장 ' + date(s.base_time) + ' · ' + s.base_runs + '회 · 표본 ' + s.base_samples + '개 · 필수 코드 ' +
    s.checked_regions + '개 · 추가 ' + s.optional_regions + '개' : '아직 저장된 기준이 없습니다.');
  const header = element('tr');
  const columns = current ? ['영역','현재','주의 경계','위험 경계','상태'] : ['영역','최소','최대','주의 경계','위험 경계'];
  header.append(...columns.map(name => element('th',name)));
  $('memory-head').replaceChildren(header);
  const rows = [];
  for (const [k,name] of Object.entries(labels)) {
    const row = element('tr'), bound = b?.[k];
    const cells = current ? [name,fmt(s.rss?.[k])] : [name,fmt(bound?.min),fmt(bound?.max)];
    cells.push(fmt(bound?.limit),fmt(bound?.danger));
    row.append(...cells.map(value => element('td',value)));
    if (current) {
      const severity = isLive(s) && s.rss ? s.issues[k]?.level || 'ok' : 'info';
      const td = element('td');
      td.append(element('span',severity === 'info' ? (s.calibration ? '측정 중' : '미확인') : levels[severity],'pill '+severity));
      row.append(td);
    }
    rows.push(row);
  }
  $('memory-rows').replaceChildren(...rows);
  $('extra').hidden = !s.candidate_optional.length;
  text('optional',s.candidate_optional.join('\n'));
}

function showDialog(id,title) {
  for (const part of ['help-text','choices','confirm-box']) $(part).hidden = part !== id;
  text('modal-title',title);
  if (!$('modal').open) $('modal').showModal();
  if (id === 'confirm-box') $('cancel').focus();
}
function requestAction(button) {
  const name = button.dataset.act;
  const prompts = {
    close:'앱이 닫히고 저장하지 않은 작업과 측정값은 사라져요. 이미 저장한 기준은 유지됩니다.',
    freeze:'앱이 멈추고 입력을 받지 않습니다. 대시보드에서 다시 재개할 수 있어요.',
    force_resume:'현재 코드 검사 결과는 ' + hashName(state.hash) + '입니다. 검증되지 않은 코드가 실행될 수 있어요. ' +
      (state.demo ? '재개 후 10초 안에 시연 도구에서 복원을 누르세요.' : '재개 직후 코드를 다시 검사합니다.'),
    approve:'현재 주의 경고만 허용해요. 메모리와 코드를 다시 검사하고, 정상 기준은 변경하지 않습니다.'
  };
  if (state.bounds && ['save','save_watch'].includes(name)) prompts[name] = '이 앱에 저장된 정상 기준을 이번 측정값으로 교체합니다. 신뢰할 수 있는 실행인지 확인하세요.';
  if (state.pid && ['guided','calibrate','calibrate_manual'].includes(name)) {
    prompts[name] = '실행 중인 앱을 닫고 새로 측정합니다. 저장하지 않은 작업과 이번 측정 결과는 사라져요.';
  }
  if (prompts[name]) {
    pending = {name, revision:state.revision};
    text('confirm-text',prompts[name]);
    text('confirm',button.querySelector('b')?.textContent || button.textContent.trim());
    showDialog('confirm-box',$('confirm').textContent + ' 확인');
    return;
  }
  $('modal').close();
  action(name);
}

async function fetchJSON(url, options = {}) {
  const r = await fetch(url,{signal:AbortSignal.timeout(12000),...options});
  const data = await r.json().catch(() => null);
  if (r.status === 403) throw Error('제어 권한이 만료됐어요. 페이지를 새로고침하세요.');
  if (!r.ok || !data) throw Error(data?.error || '서버 응답 오류 (' + r.status + ')');
  return data;
}
function connection(ok) {
  online = ok;
  text('connection',ok ? '연결됨' : '연결 끊김');
  $('connection').className = ok ? 'online' : 'offline';
  if (!ok) {
    document.querySelectorAll('[data-act],#target-select,#options,#confirm').forEach(b => b.disabled = true);
    notice('서버와 연결이 끊겼어요. 표시된 값은 마지막 수신 상태입니다. 자동으로 재연결합니다.');
  } else $('confirm').disabled = false;
}
async function refresh(includeEvents = true) {
  if (busy || refreshing) return;
  refreshing = true;
  const id = generation;
  try {
    const s = await fetchJSON('/api/state');
    if (id !== generation || busy) return;
    connection(true);
    render(s);
    if (includeEvents && !browsing) loadEvents();
  } catch (err) {
    if (id === generation) {
      console.error(err);
      connection(false);
    }
  } finally { refreshing = false; }
}
async function action(name,extra = {}, revision = state.revision) {
  if (!state || busy || !online) return;
  busy = true;
  generation++;
  message = '';
  render(state);
  try {
    const s = await fetchJSON('/api/action/' + name,{
      method:'POST',
      headers:{'Content-Type':'application/json','X-Control-Token':document.querySelector('meta[name=control-token]').content},
      body:JSON.stringify({revision,...extra})
    });
    render(s);
    if (name !== 'select') window.scrollTo(0,0);
  } catch (e) {
    message = e.message;
    window.scrollTo(0,0);
  } finally {
    busy = false;
    render(state);
    refresh();
  }
}

function route(scroll = true) {
  const log = logPage();
  $('overview').hidden = log || !state;
  $('events').hidden = !log || !state;
  text('page-title',log ? '감시 기록' : '감시 대시보드');
  if (state) {
    const label = $('phase').textContent;
    const nextTitle = 'MemWatch v6 · ' + (log ? '이벤트 기록' : label);
    if (document.title !== nextTitle) document.title = nextTitle;
  }
  const active = log ? 'nav-log' : 'nav-home';
  $(active).setAttribute('aria-current','page');
  $(log ? 'nav-home' : 'nav-log').removeAttribute('aria-current');
  updateAlert();
  if (scroll) {
    window.scrollTo(0,0);
    if (state) {
      resetEvents();
      loadEvents();
    }
  }
}
function updateAlert() {
  const tone = $('hero').dataset.tone;
  const alert = isLive(state || {}) && ['danger','warning','unknown'].includes(tone);
  $('alert-link').hidden = !alert || (!logPage() && $('hero').getBoundingClientRect().bottom > 40);
  if (alert) {
    $('alert-link').className = tone;
    text('alert-link',$('headline').textContent + '  ·  대응 보기 ↑');
  }
}
$('alert-link').onclick = () => {
  if (logPage()) location.hash = 'overview';
  window.scrollTo(0,0);
};
window.addEventListener('scroll',updateAlert,{passive:true});
function resetEvents() {
  eventVersion++;
  lastEvents = '';
  olderThan = 0;
  query = level = '';
  browsing = false;
  $('filter').reset();
  $('event-list').replaceChildren();
  $('more').hidden = true;
}
function explainEvent(row) {
  const d = row.detail;
  switch (row.kind) {
    case 'hash':
      return d.reason + ' · ' + describeHash(d);
    case 'freeze':
      return d.reason + ' · 앱의 입력과 실행을 일시 정지했어요.';
    case 'force_resume':
      return d.demo_restore_seconds ? '시연 앱에 복원 시간을 ' + d.demo_restore_seconds + '초 부여했어요.' : '재개한 뒤 즉시 코드를 검사해요.';
    case 'rss':
      return Object.entries(d.regions || {}).map(([key,v]) =>
        labels[key] + ' ' + levels[v.level] + ' · ' + fmt(v.current) + ' MiB').join(' / ') || '메모리 사용량이 정상 범위로 돌아왔어요.';
    case 'calibration_run':
      return d.run + '회차에서 표본 ' + d.samples + '개를 수집했어요.';
    case 'calibrate':
      return (d.guided ? '자동 측정' : d.manual ? '직접 측정' : '고정 표본 측정') + ' · 총 ' + d.runs + '회';
    case 'baseline':
      return d.runs + '회 실행하고 표본 ' + d.samples + '개를 정상 기준으로 저장했어요.';
    case 'approval_result':
      return '코드 검사 ' + hashes[d.hash_result] + ' · ' + (d.approved ? '이번 경고만 허용했어요.' : '허용하지 않았어요.');
    default:
      return d.error || d.reason || row.message;
  }
}
function eventRow(row,short) {
  const detail = element('details',null,'event'), summary = element('summary');
  const stamp = new Date(row.ts*1000);
  const time = short && stamp.toDateString() === new Date().toDateString() ? clock(row.ts) : date(row.ts);
  summary.append(element('time',time),element('span',levels[row.level] || row.level,'pill '+row.level),
    element('span',row.message));
  detail.dataset.id = row.id;
  const raw = element('details',null,'raw');
  raw.append(element('summary','기술 정보'),element('pre',JSON.stringify({ID:row.id,PID:row.pid,프로필:row.profile,유형:row.kind,...row.detail},null,2)));
  detail.append(summary,element('p',explainEvent(row)),element('small',(row.pid ? 'PID ' + row.pid + ' · ' : '') + '기록 #' + row.id),raw);
  return detail;
}
let eventLoading = false;
async function loadEvents(append = false) {
  if (eventLoading || !state) return;
  eventLoading = true;
  const version = eventVersion, short = !logPage();
  const list = $(short ? 'recent-list' : 'event-list');
  try {
    const params = new URLSearchParams({target:state.target.id,q:query,level});
    $('export').href = '/api/report.csv?' + params;
    if (append) params.set('before',olderThan);
    const data = await fetchJSON('/api/events?' + params);
    if (version !== eventVersion) return;
    const key = String(data.events[0]?.id || 'empty');
    if (!append && lastEvents === key) return;
    const opened = new Map(Array.from(list.querySelectorAll('.event[open]'),d => [d.dataset.id,d.querySelector('.raw').open]));
    if (!append) {
      list.replaceChildren();
      lastEvents = key;
    }
    for (const row of short ? data.events.slice(0,3) : data.events) {
      const d = eventRow(row,short);
      d.open = opened.has(d.dataset.id);
      d.querySelector('.raw').open = !!opened.get(d.dataset.id);
      list.append(d);
    }
    if (!list.children.length) list.append(element('p',short ? '측정을 시작하면 이곳에 활동이 기록돼요.' : '조건에 맞는 기록이 없습니다.','empty'));
    if (data.events.length) olderThan = data.events.at(-1).id;
    $('more').hidden = !data.more;
    if (!short) text('filter-note', (level ? levels[level] : '전체') + (query ? ' · “' + query + '”' : '') +
      ' · ' + list.querySelectorAll('.event').length + '건 표시' + (data.more ? ' · 이전 기록 있음' : '') +
      (browsing ? ' · 목록 갱신 일시 정지' : '') + ' · CSV에는 검색 결과 전체가 저장돼요.');
  } catch (err) {
    lastEvents = '';
    list.replaceChildren(element('p','기록을 불러오지 못했어요.','empty'));
    browsing = false;
  } finally {
    eventLoading = false;
    if (version !== eventVersion) loadEvents();
  }
}
$('help').onclick = () => showDialog('help-text','MemWatch 사용법');
$('options').onclick = () => showDialog('choices','측정 방법 선택');
$('dismiss').onclick = $('cancel').onclick = () => $('modal').close();
$('confirm').onclick = () => {
  $('modal').close();
  action(pending.name,{},pending.revision);
};
for (const button of document.querySelectorAll('[data-act]')) button.onclick = () => requestAction(button);
$('target-select').onchange = e => action('select',{target:e.target.value});
$('map-view').ontoggle = async () => {
  if (!$('map-view').open) return;
  const pid = state.pid;
  text('map-rows','');
  text('map-note','조회 중');
  try {
    const snap = await fetchJSON('/api/mappings');
    if (snap.pid !== pid || state.pid !== pid) return;
    text('map-note',clock(snap.ts) + ' · 가상 주소 범위, 권한, 실제 RSS');
    text('map-rows',snap.mappings.map(r =>
      labels[r.region] + '  ' + r.start + '–' + r.end + '  ' + r.perms + '  ' + r.rss + ' KiB  ' + r.path).join('\n'));
  } catch (err) { text('map-note',err.message); }
};
$('filter').onsubmit = e => {
  e.preventDefault();
  query = $('query').value;
  level = $('level').value;
  browsing = false;
  lastEvents = '';
  eventVersion++;
  loadEvents();
};
$('filter').querySelector('[type=reset]').onclick = e => {
  e.preventDefault();
  resetEvents();
  loadEvents();
};
$('more').onclick = () => {
  if (eventLoading) return;
  browsing = true;
  loadEvents(true);
};
window.addEventListener('hashchange',() => route());
route(false);
refresh();
// Keep the label close to each acknowledged Tk action without fetching extra event pages.
let cycle = 0;
setInterval(() => {
  cycle = (cycle + 1) % 4;
  if (cycle === 0) refresh();
  else if (online && state?.calibration?.guided && !document.hidden) refresh(false);
},250);
