export async function clickTvOption(page, selector) {
  const toggle = '[data-tv-options-toggle]';
  await page.waitForSelector(toggle, {visible: true});
  if (await page.$eval('.tv-options', menu => !menu.open)) await page.click(toggle);
  await page.click(selector);
}
