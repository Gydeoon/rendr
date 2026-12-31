// Rendr hosts the portable Blur v2.45 window and passes subtitle options to its video script.
#define UNICODE
#define _UNICODE
#define _WIN32_WINNT 0x0601
#define NOMINMAX
#include <windows.h>
#include <commdlg.h>
#include <shellapi.h>
#include <algorithm>
#include <string>

using std::wstring;
enum { Off=101, Manual, Auto, Language, Style, Layout, Browse, Write, Output, Hint, Target,
       ModeLabel, LanguageLabel, TargetLabel, StyleLabel, FileLabel, LayoutLabel, Review, Edit, Track, TrackLabel };
const wchar_t *languages[]={L"auto",L"id",L"en",L"mixed"};
const int panelHeight=106;
const COLORREF bg=RGB(5,5,5), surface=RGB(16,16,16), ink=RGB(234,234,234), muted=RGB(170,170,170);
const COLORREF active=RGB(238,238,238), outline=RGB(70,70,70);
HWND app, blur;
PROCESS_INFORMATION process = {};
HANDLE reviewProcess, overlayProcess;
DWORD started;
int stage;
// Stage numbers are shared with rendr.subtitle_stage().
const wchar_t *stages[]={L"Memeriksa video",L"Membaca audio",L"Mendeteksi jeda ucapan",
    L"Transkripsi (CUDA)",L"Transkripsi (CPU)",L"CUDA gagal, transkripsi ulang (CPU)",
    L"Menerjemahkan teks",L"Menulis SRT",L"Subtitle siap. Lihat progres video di Blur.",
    L"Ucapan tidak terdeteksi. Render tanpa subtitle.",L"Video tanpa audio. Render tanpa subtitle."};
bool closing=false;
HFONT body, smallFont;
HBRUSH base;
WNDPROC comboProc;
wstring root, session, subtitle;
int mode = Off;

HWND item(int id) { return GetDlgItem(app,id); }
int choice(int id) { return (int)SendMessage(item(id), CB_GETCURSEL, 0, 0); }
wstring trackNumber() { return wstring(1,L'1'+choice(Track)); }
void error(const wchar_t *msg) {
    HWND previous=GetFocus();
    MessageBox(app,msg,L"Rendr",MB_ICONERROR);
    if (previous && GetParent(previous)==app && IsWindowVisible(previous)) SetFocus(previous);
}
void add(int id, const wchar_t *type, const wchar_t *title, DWORD flags) {
    HWND child=CreateWindow(type,title,WS_CHILD | WS_VISIBLE | flags,0,0,10,10,app,(HMENU)(INT_PTR)id,nullptr,nullptr);
    SendMessage(child,WM_SETFONT,(WPARAM)(id==Hint || id==TrackLabel || (id>=ModeLabel && id<=LayoutLabel) ? smallFont : body),TRUE);
}
void paintControl(HWND w,HDC dc,RECT r,bool selected,bool pressed,bool dropdown) {
    bool enabled=IsWindowEnabled(w), focused=enabled && GetFocus()==w;
    FillRect(dc,&r,base);
    auto pen=SelectObject(dc,GetStockObject(DC_PEN));
    auto brush=SelectObject(dc,GetStockObject(DC_BRUSH));
    SetDCPenColor(dc,focused ? RGB(115,190,255) : selected && enabled ? active : outline);
    SetDCBrushColor(dc,selected ? (enabled ? active : muted) : pressed ? RGB(43,43,43) : surface);
    RoundRect(dc,r.left,r.top,r.right,r.bottom,11,11);
    if (focused) {
        SetDCPenColor(dc,selected ? RGB(14,78,145) : RGB(115,190,255));
        RoundRect(dc,r.left+2,r.top+2,r.right-2,r.bottom-2,8,8);
    }
    SelectObject(dc,pen); SelectObject(dc,brush);
    wchar_t title[512]={}; GetWindowText(w,title,512);
    InflateRect(&r,dropdown ? -10 : -6,0);
    SetBkMode(dc,TRANSPARENT); SetTextColor(dc,selected ? bg : enabled ? ink : muted);
    SelectObject(dc,body);
    if (dropdown) {
        DrawText(dc,L"⌄",-1,&r,DT_RIGHT | DT_SINGLELINE | DT_VCENTER);
        r.right-=15;
    }
    DrawText(dc,title,-1,&r,DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX | DT_END_ELLIPSIS | (dropdown ? DT_LEFT : DT_CENTER));
}
LRESULT CALLBACK drawCombo(HWND w,UINT msg,WPARAM wp,LPARAM lp) {
    if (msg!=WM_PAINT) return CallWindowProc(comboProc,w,msg,wp,lp);
    PAINTSTRUCT ps; HDC dc=BeginPaint(w,&ps);
    RECT r; GetClientRect(w,&r);
    paintControl(w,dc,r,false,false,true);
    EndPaint(w,&ps); return 0;
}
void combo(int id, std::initializer_list<const wchar_t*> labels) {
    add(id,L"COMBOBOX",L"",WS_TABSTOP | CBS_DROPDOWNLIST | CBS_OWNERDRAWFIXED | CBS_HASSTRINGS);
    for (auto s : labels) SendMessage(item(id),CB_ADDSTRING,0,(LPARAM)s);
    SendMessage(item(id),CB_SETCURSEL,0,0);
    comboProc=(WNDPROC)SetWindowLongPtr(item(id),GWLP_WNDPROC,(LONG_PTR)drawCombo);
}
void arrange() {
    RECT r; GetClientRect(app,&r);
    int w=r.right, y=r.bottom-panelHeight;
    if (blur) SetWindowPos(blur,nullptr,0,0,w,y,SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS);
    MoveWindow(item(ModeLabel),18,y+8,210,20,TRUE);
    for (int id=Off;id<=Auto;id++) MoveWindow(item(id),18+68*(id-Off),y+30,62,32,TRUE);
    MoveWindow(item(TrackLabel),226,y+8,78,20,TRUE);
    MoveWindow(item(Track),226,y+30,76,208,TRUE);
    int step=(w-310-120)/3;
    int x=310;
    for (auto field : {std::pair<int,int>{LanguageLabel,Language},{TargetLabel,Target},{StyleLabel,Style}}) {
        MoveWindow(item(field.first),x,y+8,step-8,20,TRUE);
        MoveWindow(item(field.second),x,y+30,step-8,180,TRUE);
        x+=step;
    }
    MoveWindow(item(FileLabel),226,y+8,220,20,TRUE);
    MoveWindow(item(Browse),226,y+30,w-456,32,TRUE);
    MoveWindow(item(Write),w-222,y+30,94,32,TRUE);
    MoveWindow(item(LayoutLabel),w-120,y+8,104,20,TRUE);
    MoveWindow(item(Layout),w-120,y+30,104,180,TRUE);
    MoveWindow(item(Hint),18,y+73,w-282,26,TRUE);
    for (int id : {Review,Edit}) MoveWindow(item(id),w-256,y+67,108,29,TRUE);
    MoveWindow(item(Output),w-140,y+67,124,29,TRUE);
    InvalidateRect(app,nullptr,TRUE);
}

bool translationReady(int target) {
    wstring model=target==1 ? L".local\\models\\opus-en-id\\" : L".local\\models\\opus-id-en\\";
    for (auto name : {L"model.bin",L"config.json",L"shared_vocabulary.json",L"source.spm",L"target.spm"})
        if (GetFileAttributes((model+name).c_str())==INVALID_FILE_ATTRIBUTES) return false;
    for (auto name : {L"translation.py", L".local\\translate\\ctranslate2\\ctranslate2.dll",
                      L".local\\translate\\ctranslate2\\_ext.cp312-win_amd64.pyd",
                      L".local\\translate\\sentencepiece\\_sentencepiece.cp312-win_amd64.pyd",
                      L".local\\translate\\numpy\\__init__.py"})
        if (GetFileAttributes(name)==INVALID_FILE_ATTRIBUTES) return false;
    return true;
}
bool saveOptions() {
    const wchar_t *modes[]={L"off",L"manual",L"auto"};
    const wchar_t *styles[]={L"highlight",L"classic",L"pop"};
    wstring data=wstring(modes[mode-Off])+L"\n"+languages[choice(Language)]+L"\n"+styles[choice(Style)]
                 +(choice(Layout) ? L"\nvertical\n" : L"\noriginal\n")+subtitle;
    if (mode==Auto) {
        data+=L"\n";
        if (choice(Target)) data+=languages[choice(Target)];
        data+=L"\n"+trackNumber();
    }
    wstring temp=session+L".tmp";
    HANDLE f=CreateFile(temp.c_str(),GENERIC_WRITE,0,nullptr,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
    if (f==INVALID_HANDLE_VALUE) return false;
    DWORD bytes=(DWORD)(data.size()*sizeof(wchar_t)), written=0;
    BOOL ok=WriteFile(f,data.data(),bytes,&written,nullptr);
    CloseHandle(f);
    return ok && written==bytes && MoveFileEx(temp.c_str(),session.c_str(),MOVEFILE_REPLACE_EXISTING);
}
void showHint() {
    if (reviewProcess || overlayProcess) {
        if (reviewProcess && !IsWindowEnabled(item(Review))) return;
        if (stage>=8) { SetWindowText(item(Hint),stages[stage]); return; }
        DWORD seconds=(GetTickCount()-started)/1000;
        wchar_t text[160];
        wsprintf(text,L"%s  ·  %02u:%02u%s",stages[stage],seconds/60,seconds%60,
                 reviewProcess ? L"  ·  Esc untuk batal" : L"");
        SetWindowText(item(Hint),text);
        return;
    }
    bool translating=mode==Auto && choice(Target) && choice(Target)!=choice(Language);
    SetWindowText(item(Hint),mode==Off ? L"Tanpa subtitle. Atur efek di Config sebelum membuka video."
        : mode==Auto && choice(Language)==3 ? L"Campuran: deteksi ulang setelah jeda panjang. Lebih lambat."
        : translating && !choice(Style) ? L"Track hanya untuk subtitle. Terjemahan memakai Classic per frasa."
        : translating ? L"Track hanya untuk subtitle. Terjemahan memakai waktu per frasa."
        : mode==Auto ? L"Track hanya untuk subtitle. Cek SRT tanpa render video."
        : subtitle.empty() ? L"Pilih SRT / ASS atau tulis SRT, lalu simpan sebelum memasukkan video."
        : L"Simpan (Ctrl+S), lalu buka video di Blur. Subtitle berlaku untuk semua klip.");
}
void update() {
    for (int id : {TrackLabel,Track,LanguageLabel,Language,TargetLabel,Target,StyleLabel,Style,Review}) ShowWindow(item(id),mode==Auto ? SW_SHOWNA : SW_HIDE);
    for (int id : {FileLabel,Browse,Write}) ShowWindow(item(id),mode==Manual ? SW_SHOWNA : SW_HIDE);
    ShowWindow(item(Edit),mode==Manual && !subtitle.empty() ? SW_SHOWNA : SW_HIDE);
    for (int id=Off;id<=Auto;id++) InvalidateRect(item(id),nullptr,TRUE);
    bool translating=mode==Auto && choice(Target) && choice(Target)!=choice(Language);
    if (translating && !translationReady(choice(Target))) {
        SendMessage(item(Target),CB_SETCURSEL,0,0);
        InvalidateRect(item(Target),nullptr,TRUE);
        error(L"Terjemahan belum siap. Bahasa teks kembali ke Asli. Tutup Rendr lalu jalankan python setup.py --translate.");
    }
    showHint();
    if (!saveOptions()) {
        ShowWindow(blur,SW_HIDE);
        error(L"Pengaturan subtitle gagal disimpan. Buka ulang Rendr.");
        PostMessage(app,WM_CLOSE,0,0);
    }
}

void editSubtitle() {
    if (GetFileAttributes(subtitle.c_str())==INVALID_FILE_ATTRIBUTES) {
        error(L"Subtitle tidak ditemukan. Pilih ulang berkas SRT atau ASS."); return;
    }
    wchar_t dir[MAX_PATH]; GetSystemDirectory(dir,MAX_PATH);
    if ((INT_PTR)ShellExecute(app,L"open",(wstring(dir)+L"\\notepad.exe").c_str(),(L"\""+subtitle+L"\"").c_str(),nullptr,SW_SHOW)<=32)
        error(L"Notepad gagal dibuka. Buka berkas subtitle dengan editor teks.");
}
void useManual(const wstring &path) {
    mode=Manual;
    subtitle=path;
    SetWindowText(item(Browse),subtitle.substr(subtitle.find_last_of(L"\\/")+1).c_str());
    update();
}
void manualFile(bool create) {
    wchar_t path[32768]={};
    OPENFILENAME ofn={sizeof(ofn)};
    ofn.hwndOwner=app; ofn.lpstrFile=path; ofn.nMaxFile=32768;
    ofn.lpstrFilter=create ? L"SubRip\0*.srt\0" : L"Subtitle\0*.srt;*.ass\0";
    ofn.lpstrDefExt=L"srt";
    ofn.Flags=OFN_EXPLORER | OFN_NOCHANGEDIR | OFN_PATHMUSTEXIST;
    if (create) {
        ofn.lpstrInitialDir=L".local\\renders";
        if (!GetSaveFileName(&ofn)) return;
        HANDLE f=CreateFile(path,GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
        if (f==INVALID_HANDLE_VALUE) { error(L"Gunakan nama SRT baru di folder yang bisa ditulis."); return; }
        const char example[]="1\r\n00:00:00,000 --> 00:00:02,000\r\nTeks pertama\r\n\r\n2\r\n00:00:02,000 --> 00:00:04,000\r\nTeks kedua\r\n";
        DWORD n=0; BOOL ok=WriteFile(f,example,sizeof(example)-1,&n,nullptr); CloseHandle(f);
        if (!ok || n!=sizeof(example)-1) { DeleteFile(path); error(L"Gagal menulis SRT."); return; }
    } else {
        ofn.Flags |= OFN_FILEMUSTEXIST;
        if (!GetOpenFileName(&ofn)) return;
    }
    useManual(path);
    if (create) editSubtitle();
}

void reviewBusy(bool busy) {
    for (int id : {Off,Manual,Auto,Track,Language,Target,Style,Layout}) EnableWindow(item(id),!busy);
    if (blur) EnableWindow(blur,!busy);
    EnableWindow(item(Review),TRUE);
    SetWindowText(item(Review),busy ? L"Batalkan" : L"Cek SRT...");
    SetFocus(item(Review));
}
void cancelReview() {
    HANDLE file=CreateFile((session+L".cancel").c_str(),GENERIC_WRITE,0,nullptr,OPEN_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
    if (file==INVALID_HANDLE_VALUE) { error(L"Tidak dapat membatalkan. Tunggu ekspor selesai."); return; }
    CloseHandle(file);
    EnableWindow(item(Review),FALSE);
    SetWindowText(item(Hint),L"Membatalkan ekspor SRT...");
}
void startReview() {
    wchar_t path[32768]={};
    OPENFILENAME ofn={sizeof(ofn)};
    ofn.hwndOwner=app; ofn.lpstrFile=path; ofn.nMaxFile=32768;
    ofn.lpstrTitle=L"Cek dan ekspor SRT tanpa render video";
    ofn.lpstrFilter=L"Video\0*.mp4;*.mkv;*.mov;*.webm;*.avi;*.m4v;*.ts;*.flv\0Semua berkas\0*.*\0";
    ofn.Flags=OFN_EXPLORER | OFN_NOCHANGEDIR | OFN_FILEMUSTEXIST | OFN_DONTADDTORECENT;
    if (!GetOpenFileName(&ofn)) {
        if (CommDlgExtendedError()) error(L"Tidak dapat membuka pemilih video.");
        SetFocus(item(Review));
        return;
    }
    wstring exe=root+L"\\.local\\blur\\{app}\\lib\\vapoursynth\\python.exe";
    wstring cmd=L"\""+exe+L"\" -I -S -X utf8 -c \"import sys;sys.path.insert(0,'.');import rendr;rendr.review()\""
                L" --language "+languages[choice(Language)];
    cmd+=L" --track "+trackNumber();
    if (choice(Target)) cmd+=wstring(L" --translate ")+languages[choice(Target)];
    if (choice(Layout)) cmd+=L" --vertical";
    cmd+=L" \""+wstring(path)+L"\"";
    STARTUPINFO si={sizeof(si)};
    PROCESS_INFORMATION pi={};
    DeleteFile((session+L".review").c_str());
    DeleteFile((session+L".cancel").c_str());
    if (!CreateProcess(exe.c_str(),&cmd[0],nullptr,nullptr,FALSE,CREATE_NO_WINDOW,nullptr,root.c_str(),&si,&pi)) {
        error(L"Tidak dapat memulai ekspor SRT. Periksa instalasi dengan python setup.py --ai."); return;
    }
    CloseHandle(pi.hThread);
    reviewProcess=pi.hProcess;
    started=GetTickCount(); stage=0;
    reviewBusy(true);
    showHint();
}
void finishReview() {
    DWORD status=1;
    GetExitCodeProcess(reviewProcess,&status);
    CloseHandle(reviewProcess); reviewProcess=nullptr;
    reviewBusy(false);
    bool cancelled=DeleteFile((session+L".cancel").c_str())!=0;
    if (closing) { PostMessage(app,WM_CLOSE,0,0); return; }
    if (cancelled || status==130) {
        SetWindowText(item(Hint),status ? L"Ekspor SRT dibatalkan." : L"SRT sudah tersimpan di Folder SRT.");
        return;
    }
    wstring result=session+L".review";
    HANDLE file=CreateFile(result.c_str(),GENERIC_READ,0,nullptr,OPEN_EXISTING,0,nullptr);
    wchar_t message[32768]={};
    if (file!=INVALID_HANDLE_VALUE) {
        DWORD bytes=0;
        if (!ReadFile(file,message,sizeof(message)-sizeof(wchar_t),&bytes,nullptr) || bytes%2) message[0]=0;
        CloseHandle(file);
        DeleteFile(result.c_str());
    }
    if (status || !message[0] || GetFileAttributes(message)==INVALID_FILE_ATTRIBUTES) {
        SetWindowText(item(Hint),L"Ekspor gagal. Periksa pilihan, lalu coba Cek SRT lagi.");
        error((wstring(L"Ekspor SRT gagal. Track suara ")+trackNumber()+L" · "+stages[stage]+L"\n"+
               (status && message[0] ? message : L"Periksa video dan instalasi Rendr.")).c_str());
        return;
    }
    useManual(message);
    SetFocus(item(Edit));
    editSubtitle();
}

BOOL CALLBACK findBlur(HWND w,LPARAM) {
    DWORD pid; GetWindowThreadProcessId(w,&pid);
    if (pid!=process.dwProcessId || !IsWindowVisible(w)) return TRUE;
    wchar_t title[64]={}; GetWindowText(w,title,64);
    if (wcscmp(title,L"Blur")) return TRUE;
    blur=w;
    return FALSE;
}

LRESULT CALLBACK windowProc(HWND w, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_CREATE:
        app=w;
        add(ModeLabel,L"STATIC",L"Subtitle",0);
        for (auto b : {std::pair<int,const wchar_t*>{Off,L"Off"},{Manual,L"Manual"},{Auto,L"Auto"}})
            add(b.first,L"BUTTON",b.second,WS_TABSTOP | BS_OWNERDRAW);
        add(TrackLabel,L"STATIC",L"Track suara",0);
        combo(Track,{L"1",L"2",L"3",L"4",L"5",L"6"});
        add(LanguageLabel,L"STATIC",L"Bahasa suara",0);
        combo(Language,{L"Deteksi",L"Indonesia",L"English",L"Campuran"});
        add(TargetLabel,L"STATIC",L"Bahasa teks",0);
        combo(Target,{L"Asli",L"Indonesia",L"English"});
        add(StyleLabel,L"STATIC",L"Gaya",0);
        combo(Style,{L"Highlight",L"Classic",L"Pop"});
        add(FileLabel,L"STATIC",L"Berkas subtitle",0);
        add(Browse,L"BUTTON",L"Pilih SRT / ASS...",WS_TABSTOP | BS_OWNERDRAW);
        add(Write,L"BUTTON",L"Tulis SRT",WS_TABSTOP | BS_OWNERDRAW);
        add(LayoutLabel,L"STATIC",L"Video",0);
        combo(Layout,{L"Rasio asli",L"Crop 9:16"});
        add(Hint,L"STATIC",L"",SS_NOPREFIX | SS_ENDELLIPSIS);
        add(Review,L"BUTTON",L"Cek SRT...",WS_TABSTOP | BS_OWNERDRAW);
        add(Edit,L"BUTTON",L"Edit teks",WS_TABSTOP | BS_OWNERDRAW);
        add(Output,L"BUTTON",L"Folder SRT",WS_TABSTOP | BS_OWNERDRAW);
        update();
        return 0;
    case WM_GETMINMAXINFO:
        ((MINMAXINFO*)lp)->ptMinTrackSize={770,460}; return 0;
    case WM_SIZE:
        if (wp!=SIZE_MINIMIZED) arrange();
        return 0;
    case WM_SETFOCUS:
        SetFocus(item(reviewProcess ? Review : mode));
        return 0;
    case WM_APP+1:
        if (lp<1 || lp>=(LPARAM)(sizeof(stages)/sizeof(*stages))) return 0;
        if (reviewProcess) {
            if (wp!=GetProcessId(reviewProcess)) return 0;
        } else if (!overlayProcess || wp!=GetProcessId(overlayProcess)) {
            // Blur can stop VSPipe mid-transcription, before its final notification.
            if (overlayProcess) CloseHandle(overlayProcess);
            overlayProcess=OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION,FALSE,(DWORD)wp);
            if (!overlayProcess) return 0;
            started=GetTickCount();
        }
        stage=(int)lp;
        showHint();
        return 0;
    case WM_TIMER:
        if (WaitForSingleObject(process.hProcess,0)==WAIT_OBJECT_0) {
            if (!blur) error(L"Blur gagal dijalankan. Periksa runtime dengan python setup.py.");
            DestroyWindow(w);
        } else if (reviewProcess && WaitForSingleObject(reviewProcess,0)==WAIT_OBJECT_0) {
            finishReview();
        } else if (!blur) {
            EnumWindows(findBlur,0);
            if (blur) {
                LONG style=GetWindowLong(blur,GWL_STYLE);
                SetWindowLong(blur,GWL_STYLE,(style & ~WS_OVERLAPPEDWINDOW) | WS_CHILD);
                SetParent(blur,w);
                if (GetParent(blur)!=w) { error(L"Tidak bisa memuat jendela Blur."); PostMessage(w,WM_CLOSE,0,0); return 0; }
                SetWindowPos(blur,nullptr,0,0,0,0,SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED | SWP_SHOWWINDOW);
                arrange();
                if (reviewProcess) EnableWindow(blur,FALSE);
                else if (GetFocus()==blur || GetFocus()==w) SetFocus(item(mode));
                SetTimer(w,1,500,nullptr);
            }
        } else if (reviewProcess || overlayProcess) {
            if (overlayProcess && WaitForSingleObject(overlayProcess,0)==WAIT_OBJECT_0) {
                CloseHandle(overlayProcess); overlayProcess=nullptr;
            }
            if (!overlayProcess || stage<8) showHint();
        }
        return 0;
    case WM_COMMAND: {
        int id=LOWORD(wp);
        if (reviewProcess && id!=Output) {
            if (id==Review) cancelReview();
            return 0;
        }
        if (id>=Off && id<=Auto) {
            mode=id;
            if (id==Auto && (GetFileAttributes(L".local\\models\\ggml-large-v3-turbo-q5_0.bin")==INVALID_FILE_ATTRIBUTES ||
                             GetFileAttributes(L".local\\models\\ggml-silero-v6.2.0.bin")==INVALID_FILE_ATTRIBUTES)) {
                error(L"Jalankan python setup.py --ai untuk mengunduh model subtitle."); mode=Off;
            }
            update();
        } else if (id==Browse || id==Write) manualFile(id==Write);
        else if (id==Review && mode==Auto) {
            if (overlayProcess) error(L"Tunggu render Blur selesai sebelum menjalankan Cek SRT.");
            else startReview();
        }
        else if (id==Edit && mode==Manual) editSubtitle();
        else if (id==Output) ShellExecute(w,L"open",(root+L"\\.local\\renders").c_str(),nullptr,nullptr,SW_SHOW);
        else if (HIWORD(wp)==CBN_SELCHANGE || HIWORD(wp)==CBN_SETFOCUS || HIWORD(wp)==CBN_KILLFOCUS) {
            InvalidateRect((HWND)lp,nullptr,FALSE);
            if (HIWORD(wp)==CBN_SELCHANGE) update();
        }
        return 0;
    }
    case WM_MEASUREITEM: ((MEASUREITEMSTRUCT*)lp)->itemHeight=28; return TRUE;
    case WM_DRAWITEM: {
        auto a=(DRAWITEMSTRUCT*)lp;
        if (a->CtlType==ODT_BUTTON) {
            paintControl(a->hwndItem,a->hDC,a->rcItem,(int)a->CtlID==mode,a->itemState&ODS_SELECTED,false);
            return TRUE;
        }
        if (a->itemID==(UINT)-1) return TRUE;
        RECT r=a->rcItem;
        wchar_t title[512]={};
        SendMessage(a->hwndItem,CB_GETLBTEXT,a->itemID,(LPARAM)title);
        HBRUSH fill=CreateSolidBrush((a->itemState&ODS_SELECTED) ? outline : surface);
        FillRect(a->hDC,&r,fill); DeleteObject(fill);
        if (a->itemState&ODS_FOCUS) DrawFocusRect(a->hDC,&r);
        InflateRect(&r,-6,0);
        SetBkMode(a->hDC,TRANSPARENT); SetTextColor(a->hDC,ink);
        SelectObject(a->hDC,body);
        DrawText(a->hDC,title,-1,&r,DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX | DT_END_ELLIPSIS);
        return TRUE;
    }
    case WM_CTLCOLORSTATIC:
        SetTextColor((HDC)wp,muted); SetBkColor((HDC)wp,bg); return (LRESULT)base;
    case WM_PAINT: {
        PAINTSTRUCT ps; HDC dc=BeginPaint(w,&ps);
        RECT r; GetClientRect(w,&r);
        SetBkMode(dc,TRANSPARENT); SetTextColor(dc,ink); SelectObject(dc,body);
        if (!blur) DrawText(dc,L"Memuat Blur...",-1,&r,DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        RECT line={0,r.bottom-panelHeight,r.right,r.bottom-panelHeight+1};
        SetDCBrushColor(dc,RGB(40,40,40)); FillRect(dc,&line,(HBRUSH)GetStockObject(DC_BRUSH));
        EndPaint(w,&ps); return 0;
    }
    case WM_CLOSE:
        if (reviewProcess) { closing=true; cancelReview(); return 0; }
        if (blur && IsWindow(blur)) PostMessage(blur,WM_CLOSE,0,0);
        else DestroyWindow(w);
        return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProc(w,msg,wp,lp);
}

int WINAPI WinMain(HINSTANCE h,HINSTANCE,LPSTR,int show) {
    wchar_t path[32768]; GetModuleFileName(nullptr,path,32768);
    root=wstring(path).substr(0,wstring(path).find_last_of(L'\\'));
    // Blur 2.45 reads its executable and environment through narrow Windows APIs.
    auto ascii=[](wchar_t ch) { return ch<128; };
    if (!std::all_of(root.begin(),root.end(),ascii)) {
        DWORD n=GetShortPathName(root.c_str(),path,32768);
        if (!n || n>=32768 || !std::all_of(path,path+n,ascii)) {
            error(L"Blur tidak bisa membaca lokasi aplikasi ini. Pindahkan folder Rendr ke jalur ASCII, misalnya D:\\Rendr.");
            return 1;
        }
        root=path;
    }
    if (!SetCurrentDirectory(root.c_str())) { error(L"Folder Rendr tidak dapat dibuka."); return 1; }
    wstring work=root+L"\\.local\\work";
    if (!GetTempFileName(work.c_str(),L"sub",0,path)) { error(L"Pastikan folder Rendr bisa ditulis dan jalankan python setup.py."); return 1; }
    session=path;
    SetEnvironmentVariable(L"RENDR_SESSION",session.c_str());
    SetEnvironmentVariable(L"APPDATA",(root+L"\\.local\\settings").c_str());
    SetEnvironmentVariable(L"TEMP",work.c_str()); SetEnvironmentVariable(L"TMP",work.c_str());
    body=CreateFont(-14,0,0,0,400,0,0,0,DEFAULT_CHARSET,0,0,CLEARTYPE_QUALITY,0,L"Segoe UI");
    smallFont=CreateFont(-13,0,0,0,400,0,0,0,DEFAULT_CHARSET,0,0,CLEARTYPE_QUALITY,0,L"Segoe UI");
    base=CreateSolidBrush(bg);
    WNDCLASS wc={}; wc.hInstance=h; wc.lpszClassName=L"RendrWindow"; wc.lpfnWndProc=windowProc;
    wc.hbrBackground=base; wc.hCursor=LoadCursor(nullptr,IDC_ARROW); RegisterClass(&wc);
    HWND w=CreateWindow(wc.lpszClassName,L"Rendr  ·  Blur v2.45 + Subtitle",WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN,
                        CW_USEDEFAULT,CW_USEDEFAULT,846,602,nullptr,nullptr,h,nullptr);
    if (!w) return 1;
    wchar_t panel[32]; wsprintf(panel,L"%lu",(DWORD)(UINT_PTR)w);
    SetEnvironmentVariable(L"RENDR_PANEL",panel);
    ShowWindow(w,show);
    wstring exe=root+L"\\.local\\blur\\{app}\\blur-gui.exe";
    wstring cmd=L"\""+exe+L"\"";
    int argc; auto argv=CommandLineToArgvW(GetCommandLine(),&argc);
    if (argv) {
        for (int i=1;i<argc;i++) if (GetFileAttributes(argv[i])!=INVALID_FILE_ATTRIBUTES) cmd+=L" \""+wstring(argv[i])+L"\"";
        LocalFree(argv);
    }
    STARTUPINFO si={sizeof(si)};
    if (!CreateProcess(exe.c_str(),&cmd[0],nullptr,nullptr,FALSE,CREATE_NO_WINDOW,nullptr,nullptr,&si,&process)) {
        error(L"Blur tidak ditemukan. Jalankan python setup.py."); DeleteFile(session.c_str()); return 1;
    }
    CloseHandle(process.hThread);
    SetTimer(w,1,40,nullptr);
    MSG msg;
    while (GetMessage(&msg,nullptr,0,0)>0) {
        if (msg.message==WM_KEYDOWN && msg.wParam==VK_ESCAPE && reviewProcess) {
            if (IsWindowEnabled(item(Review))) cancelReview();
            continue;
        }
        if (msg.message==WM_KEYDOWN && msg.wParam==VK_RETURN && GetParent(msg.hwnd)==w &&
            (GetWindowLong(msg.hwnd,GWL_STYLE)&0xf)==BS_OWNERDRAW) {
            if (!(msg.lParam & (1L<<30))) SendMessage(msg.hwnd,BM_CLICK,0,0);
            continue;
        }
        if (!IsDialogMessage(w,&msg)) { TranslateMessage(&msg); DispatchMessage(&msg); }
    }
    CloseHandle(process.hProcess);
    if (overlayProcess) CloseHandle(overlayProcess);
    if (reviewProcess) {
        cancelReview();
        WaitForSingleObject(reviewProcess,INFINITE);
        CloseHandle(reviewProcess);
    }
    DeleteFile(session.c_str());
    DeleteFile((session+L".review").c_str());
    DeleteFile((session+L".cancel").c_str());
    return 0;
}
