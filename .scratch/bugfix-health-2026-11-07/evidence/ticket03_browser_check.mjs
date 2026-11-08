async page => {
  const evidence = {};
  const consoleErrors = [];
  const failedRequests = [];
  const responses = [];

  page.on('console', message => {
    if (message.type() === 'error') {
      consoleErrors.push(message.text());
    }
  });
  page.on('requestfailed', request => {
    failedRequests.push({
      url: request.url(),
      failure: request.failure()?.errorText || 'unknown',
    });
  });
  page.on('response', response => {
    if (response.url().includes('/api/')) {
      responses.push({url: response.url(), status: response.status()});
    }
  });

  await page.route('**/api/jobs/offline', route => route.abort('failed'));

  async function openScenario(name) {
    await page.goto('http://127.0.0.1:8876/');
    await page.locator('#urls').fill(
      `https://www.bilibili.com/video/BV1${name}/?scenario=${name}`,
    );
    await page.locator('#goBtn').click();
    await page.waitForFunction(
      () => !document.querySelector('#goBtn').disabled,
      null,
      {timeout: 7000},
    );
    return page.evaluate(() => ({
      buttonDisabled: document.querySelector('#goBtn').disabled,
      buttonText: document.querySelector('#goText').textContent,
      summary: document.querySelector('#resSummary').textContent,
      summaryClass: document.querySelector('#resSummary span')?.className || '',
      resultBadge: document.querySelector('#resBody .video .t span')?.className || '',
      resultLabel: document.querySelector('#resBody .video .t span')?.textContent || '',
      messages: Array.from(document.querySelectorAll('#resBody .sub-msg'))
        .map(node => node.textContent),
      files: Array.from(document.querySelectorAll('#resBody a.file'))
        .map(node => node.textContent),
      runMessage: document.querySelector('#runMsg').textContent,
      percentText: document.querySelector('#pctText').textContent,
      log: document.querySelector('#log').textContent,
    }));
  }

  evidence.success = await openScenario('success');
  await page.screenshot({
    path: '.scratch/bugfix-health-2026-11-07/evidence/ticket03-success.png',
    fullPage: true,
  });

  evidence.partial = await openScenario('partial');
  await page.screenshot({
    path: '.scratch/bugfix-health-2026-11-07/evidence/ticket03-partial.png',
    fullPage: true,
  });

  evidence.partialSingle = await openScenario('partial_single');
  await page.screenshot({
    path: '.scratch/bugfix-health-2026-11-07/evidence/ticket03-partial-single.png',
    fullPage: true,
  });

  evidence.noSubtitle = await openScenario('no_subtitle');
  evidence.asrEmpty = await openScenario('asr_empty');
  evidence.asrError = await openScenario('asr_error');
  evidence.error = await openScenario('error');

  evidence.loss404 = await openScenario('loss');
  await page.screenshot({
    path: '.scratch/bugfix-health-2026-11-07/evidence/ticket03-polling-loss.png',
    fullPage: true,
  });

  evidence.invalidJson = await openScenario('invalid');
  evidence.networkExhausted = await openScenario('offline');
  evidence.consoleErrors = consoleErrors;
  evidence.failedRequests = failedRequests;
  evidence.responses = responses;

  function expect(condition, message) {
    if (!condition) throw new Error(message);
  }
  expect(!evidence.success.buttonDisabled, 'success should restore the submit button');
  expect(evidence.success.summaryClass === 'ok-badge', 'success summary badge');
  expect(evidence.success.resultBadge === 'ok-badge', 'success result badge');
  expect(evidence.partial.summaryClass === 'warn-badge', 'partial summary badge');
  expect(evidence.partial.resultBadge === 'warn-badge', 'partial result badge');
  expect(evidence.partial.files.length === 2, 'partial should retain both files');
  expect(evidence.partialSingle.files.length === 1, 'single partial should retain its file');
  expect(
    evidence.noSubtitle.resultBadge === 'warn-badge' &&
      evidence.noSubtitle.resultLabel === '未找到所选语言',
    'no-subtitle result metadata',
  );
  expect(
    evidence.asrEmpty.resultBadge === 'warn-badge' &&
      evidence.asrEmpty.resultLabel === '未识别到文字',
    'empty-ASR result metadata',
  );
  expect(
    evidence.asrError.resultBadge === 'err-badge' &&
      evidence.asrError.messages.some(message => message.includes('mock ASR failure')),
    'ASR-error result metadata',
  );
  expect(
    evidence.error.resultBadge === 'err-badge' &&
      evidence.error.messages.some(message => message.includes('mock 作业失败')),
    'job-error result metadata',
  );
  expect(evidence.loss404.percentText === '已停止', '404 should stop polling');
  expect(evidence.invalidJson.percentText === '已停止', 'invalid JSON should stop polling');
  expect(evidence.networkExhausted.percentText === '已停止', 'network retries should stop polling');
  return evidence;
}
