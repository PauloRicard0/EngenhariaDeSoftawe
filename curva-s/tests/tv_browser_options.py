def click_tv_option(page, selector):
    menu = page.locator('.tv-options')
    if menu.get_attribute('open') is None:
        menu.locator('[data-tv-options-toggle]').click()
    menu.locator(selector).click()
