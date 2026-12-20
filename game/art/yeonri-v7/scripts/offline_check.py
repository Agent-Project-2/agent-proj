"""Serve the single document in memory. Block every external request."""
def open_build(page, path):
    page.set_default_timeout(90000)
    url = 'https://yeonri.invalid/index.html'
    def serve(route):
        if route.request.url == url:
            route.fulfill(path=path.resolve(), content_type='text/html; charset=utf-8')
        else:
            route.abort()
    page.route('**/*', serve)
    page.goto(url, timeout=120000)
    page.wait_for_function("document.body.classList.contains('static') || $('poster').hidden")
