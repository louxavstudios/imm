"""Compile the native EDK Readme window and keep its lifetime tied to IMM."""
def compile_readme(template, renderer):
    marker = '/* IMM_MARKDOWN */'
    if template.count(marker) != 1:
        raise RuntimeError('Unexpected readme modal template.')
    return template.replace(marker, renderer)


def patch_edk(source):
    if 'IMM_READER_LIFETIME' in source:
        return source

    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise RuntimeError('Unexpected pinned EDK modal implementation: ' + old[:70])
        source = source.replace(old, new, 1)

    replace('#include <cctype>', '#include <cctype>\n#include <atomic>')
    replace('    webview::webview* parentWv;\n};',
            '    webview::webview* parentWv;\n    std::atomic<bool>* parentClosing;\n};')
    replace('    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);\n\n    std::string result',
            '    MSG queueMessage{};\n'
            '    PeekMessage(&queueMessage, nullptr, WM_USER, WM_USER, PM_NOREMOVE);\n'
            '    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);\n\n    std::string result')
    replace('        ShowWindow(mhwnd, SW_HIDE);\n        if (!p->useOsChrome)',
            '        ShowWindow(mhwnd, SW_HIDE);\n        modal.set_title(p->windowTitle);\n        if (!p->useOsChrome)')
    replace('        modal.run();\n    }',
            '        if (!p->parentClosing->load()) modal.run();\n    }')
    replace('    parentWv->dispatch([parentWv, resolvedValue]() {\n'
            '        parentWv->eval("window.__esd_resolveModal(" + resolvedValue + ")");\n'
            '    });',
            '    if (!p->parentClosing->load()) {\n'
            '        parentWv->dispatch([parentWv, resolvedValue]() {\n'
            '            parentWv->eval("window.__esd_resolveModal(" + resolvedValue + ")");\n'
            '        });\n'
            '    }')
    replace('    bool dragBackground = false;',
            '    // IMM_READER_LIFETIME\n'
            '    std::atomic<bool> immParentClosing{false};\n'
            '    HANDLE immModalThread = nullptr;\n'
            '    DWORD immModalThreadId = 0;\n'
            '    bool dragBackground = false;')
    replace('        w.bind("refreshApp", [&](std::string) -> std::string {',
            '        w.bind("refreshApp", [&](std::string) -> std::string {\n'
            '            if (immModalThread && WaitForSingleObject(immModalThread, 0) != WAIT_OBJECT_0) return "";')
    replace('    w.bind("_openModalNative", [&](std::string req) -> std::string {',
            '    w.bind("_openModalNative", [&](std::string req) -> std::string {\n'
            '        if (immModalThread) {\n'
            '            if (WaitForSingleObject(immModalThread, 0) != WAIT_OBJECT_0) {\n'
            '                w.eval("window.__esd_resolveModal({error: \\"Readme window is already open.\\"})");\n'
            '                return "";\n'
            '            }\n'
            '            CloseHandle(immModalThread);\n'
            '            immModalThread = nullptr;\n'
            '        }')
    replace('            &w\n        };\n        HANDLE hThread = CreateThread(nullptr, 0, ModalWindowThread, params, 0, nullptr);\n        if (hThread) CloseHandle(hThread);',
            '            &w, &immParentClosing\n'
            '        };\n'
            '        immModalThread = CreateThread(nullptr, 0, ModalWindowThread, params, 0, &immModalThreadId);\n'
            '        if (!immModalThread) {\n'
            '            delete params;\n'
            '            w.eval("window.__esd_resolveModal({error: \\"Could not open the readme window.\\"})");\n'
            '        }')
    replace('    w.run();\n    PyEval_RestoreThread(_pyThreadState);',
            '    w.run();\n'
            '    immParentClosing.store(true);\n'
            '    if (immModalThread) {\n'
            '        PostThreadMessage(immModalThreadId, WM_QUIT, 0, 0);\n'
            '        WaitForSingleObject(immModalThread, INFINITE);\n'
            '        CloseHandle(immModalThread);\n'
            '    }\n'
            '    PyEval_RestoreThread(_pyThreadState);')
    # Register WebView initialization scripts before the first navigation.
    start = source.index('    if (useSplash) {')
    end = source.index('    // 3. Create the JS', start)
    navigation = source[start:end]
    source = source[:start] + source[end:]
    replace('    // 4. Run loop', navigation + '    // 4. Run loop')
    return source
