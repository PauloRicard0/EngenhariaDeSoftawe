// Relógio das páginas nos testes em navegador: o mesmo instante fixo dos testes Python e dos servidores de demonstração
// (tests/support.py, FROZEN_UTC = quinta-feira 26/11/2026, 14:00 em São Paulo), correndo a partir dele.
// Sem isso, "pode entrar agora", expediente e atrasos mudam conforme a hora em que a suíte roda (à noite, no fim de semana).
export const FROZEN_UTC = '2026-11-26T17:00:00Z';

// Executada na página antes de qualquer script: desloca Date para o instante fixo, mantendo o relógio correndo.
export function shiftDate(offset) {
  const RealDate = Date;
  class ShiftedDate extends RealDate {
    constructor(...args) { if (args.length) super(...args); else super(RealDate.now() + offset); }
    static now() { return RealDate.now() + offset; }
  }
  globalThis.Date = ShiftedDate;
}

// Toda página aberta pelo navegador (browser.newPage ou context.newPage) nasce com o relógio alinhado.
// PCM_QA_REAL_CLOCK=1 desliga, junto com o servidor (support.start_server_clock).
export function pinBrowserClock(browser) {
  if (process.env.PCM_QA_REAL_CLOCK === '1') return 0;
  const offset = Date.parse(FROZEN_UTC) - Date.now();
  const proto = Object.getPrototypeOf(browser.defaultBrowserContext());
  if (!proto.pcmClockPinned) {
    const original = proto.newPage;
    proto.newPage = async function (...args) {
      const page = await original.apply(this, args);
      await page.evaluateOnNewDocument(shiftDate, offset);
      return page;
    };
    proto.pcmClockPinned = true;
  }
  return offset;
}
