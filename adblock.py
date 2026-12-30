"""Build the IMM ad filter into EDK's WebView2 event handler."""
DOMAINS = ('doubleclick.net','googlesyndication.com','googleadservices.com',
           'googletagservices.com','amazon-adsystem.com','adnxs.com',
           'adsrvr.org','adform.net','criteo.com','taboola.com','outbrain.com',
           'pubmatic.com','rubiconproject.com','openx.net','adtrafficquality.google')


def extend_webview(engine):
    if 'imm_ad_environment' in engine:
        return engine
    def change(old,new):
        nonlocal engine
        if engine.count(old)!=1:
            raise RuntimeError('Review the EDK WebView2 filter integration.')
        engine=engine.replace(old,new)
    change('public ICoreWebView2NavigationStartingEventHandler {',
           'public ICoreWebView2NavigationStartingEventHandler,\n      public ICoreWebView2WebResourceRequestedEventHandler {')
    change('  virtual ~webview2_com_handler() = default;', '''
  ICoreWebView2Environment *imm_ad_environment = nullptr;
  virtual ~webview2_com_handler() {
    if (imm_ad_environment) imm_ad_environment->Release();
  }
  HRESULT STDMETHODCALLTYPE Invoke(ICoreWebView2 *,
      ICoreWebView2WebResourceRequestedEventArgs *args) override {
    ICoreWebView2WebResourceResponse *empty = nullptr;
    if (imm_ad_environment && SUCCEEDED(imm_ad_environment->CreateWebResourceResponse(
        nullptr,204,L"No Content",L"Cache-Control: no-store",&empty)) && empty) {
      args->put_Response(empty);
      empty->Release();
    }
    return S_OK;
  }
''')
    change('      res = env->CreateCoreWebView2Controller(m_window, this);','''
      if (imm_ad_environment) imm_ad_environment->Release();
      imm_ad_environment = env;
      env->AddRef();
      res = env->CreateCoreWebView2Controller(m_window, this);''')
    rules = [f'L"*://{prefix}{domain}/*"' for domain in DOMAINS for prefix in ('','*.')]
    change('    webview->add_NavigationStarting(this, &token);','''
    webview->add_NavigationStarting(this, &token);
    const wchar_t *imm_ad_rules[] = {''' + ','.join(rules) + '''};
    for (auto pattern : imm_ad_rules)
      webview->AddWebResourceRequestedFilter(pattern,COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL);
    webview->add_WebResourceRequested(this, &token);''')
    return engine
