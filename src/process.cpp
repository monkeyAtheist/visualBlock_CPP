#include "process.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <mutex>
#include <system_error>
#include <thread>

#include "util.h"

#if FL_WINDOWS
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <cwchar>
#include <windows.h>
#else
#include <cerrno>
#include <csignal>
#include <fcntl.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/prctl.h>
#endif
extern char** environ;
#endif

namespace fl {

std::string Command::display() const
{
    if (!shellLine.empty()) return shellLine;
    std::string s = exe.find(' ') == std::string::npos ? exe : "\"" + exe + "\"";
    for (const std::string& a : args) {
        s += ' ';
        s += (a.empty() || a.find(' ') != std::string::npos) ? "\"" + a + "\"" : a;
    }
    return s;
}

// Le verrou des lancements : un enfant à la fois se crée (voir Process::start). Jamais détruit : à la sortie
// de l'outil, rien ne dépend de l'ordre dans lequel les variables statiques disparaissent.
static std::mutex& spawnMutex()
{
    static std::mutex* const m = new std::mutex();
    return *m;
}

#if FL_WINDOWS

// ---------------------------------------------------------------------------------------------
// Windows
// ---------------------------------------------------------------------------------------------

namespace {

// Met un argument entre guillemets selon les règles de CommandLineToArgvW / du runtime C.
std::wstring quoteArg(const std::wstring& a)
{
    if (!a.empty() && a.find_first_of(L" \t\n\v\"") == std::wstring::npos) return a;
    std::wstring out = L"\"";
    for (std::size_t i = 0;; ++i) {
        std::size_t backslashes = 0;
        while (i < a.size() && a[i] == L'\\') {
            ++i;
            ++backslashes;
        }
        if (i == a.size()) {
            out.append(backslashes * 2, L'\\');
            break;
        }
        if (a[i] == L'"') {
            out.append(backslashes * 2 + 1, L'\\');
            out.push_back(a[i]);
        } else {
            out.append(backslashes, L'\\');
            out.push_back(a[i]);
        }
    }
    out.push_back(L'"');
    return out;
}

// Le nom d'une ligne « NOM=valeur » ; les lignes « =C:=C:\\… », où Windows garde le dossier courant de chaque lecteur, en
// ont un aussi.
std::wstring variableName(const std::wstring& entry)
{
    return entry.substr(0, entry.find(L'=', 1));
}

// L'ordre et l'égalité des noms, tels que Windows les compare : sans tenir compte de la casse.
int compareNames(const std::wstring& a, const std::wstring& b)
{
    return CompareStringOrdinal(a.c_str(), static_cast<int>(a.size()), b.c_str(), static_cast<int>(b.size()), TRUE) - CSTR_EQUAL;
}

// Bloc d'environnement de l'enfant : celui du parent, avec les variables de plus de la commande et ses dossiers en tête du
// PATH. Windows demande qu'il soit trié par nom.
std::vector<wchar_t> environmentBlock(const Command& cmd)
{
    std::vector<std::wstring> entries;
    wchar_t* env = GetEnvironmentStringsW();
    for (const wchar_t* p = env; p && *p; p += std::wcslen(p) + 1) entries.emplace_back(p);
    if (env) FreeEnvironmentStringsW(env);
    const auto set = [&entries](const std::wstring& name, const std::wstring& value, const std::wstring& separator) {
        for (std::wstring& entry : entries) {
            if (compareNames(variableName(entry), name) != 0) continue;
            const std::wstring kept = variableName(entry) + L"=";   // « Path » garde sa façon de s'écrire
            entry = kept + value + (separator.empty() ? std::wstring() : separator + entry.substr(kept.size()));
            return;
        }
        entries.push_back(name + L"=" + value);
    };
    for (const auto& variable : cmd.env)
        if (!variable.first.empty()) set(widen(variable.first), widen(variable.second), std::wstring());
    if (!cmd.pathPrepend.empty()) set(L"PATH", widen(cmd.pathPrepend), L";");
    std::stable_sort(entries.begin(), entries.end(), [](const std::wstring& a, const std::wstring& b) { return compareNames(variableName(a), variableName(b)) < 0; });
    std::vector<wchar_t> block;
    for (const std::wstring& entry : entries) {
        block.insert(block.end(), entry.begin(), entry.end());
        block.push_back(L'\0');
    }
    if (block.empty()) block.push_back(L'\0');   // un bloc vide finit aussi par deux zéros
    block.push_back(L'\0');
    return block;
}

// Un Job qui tue ses processus dès que son dernier descripteur se ferme : si l'outil s'arrête, quelle qu'en soit la raison,
// le programme lancé s'arrête avec lui. nullptr si Windows le refuse.
HANDLE closingJob()
{
    const HANDLE job = CreateJobObjectW(nullptr, nullptr);
    if (!job) return nullptr;
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits;
    ZeroMemory(&limits, sizeof(limits));
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    SetInformationJobObject(job, JobObjectExtendedLimitInformation, &limits, sizeof(limits));
    return job;
}

// Demande à CreateProcessW que l'enfant naisse dans ce Job (Windows 10 ; list() est nul s'il ne sait pas). Rattaché après coup,
// il lui échappait quand l'outil était arrêté pendant qu'un antivirus retenait CreateProcessW : il restait suspendu, sans que
// rien ne le réveille, et son exécutable restait pris.
class BornIn {
public:
    explicit BornIn(HANDLE job) : job_(job)
    {
        constexpr DWORD_PTR kJobList = 0x0002000D;   // PROC_THREAD_ATTRIBUTE_JOB_LIST, que d'anciens en-têtes n'ont pas
        SIZE_T size = 0;
        InitializeProcThreadAttributeList(nullptr, 1, 0, &size);
        room_.resize(size);
        const auto list = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(room_.data());
        if (!job_ || room_.empty() || !InitializeProcThreadAttributeList(list, 1, 0, &size)) return;
        if (UpdateProcThreadAttribute(list, 0, kJobList, &job_, sizeof(job_), nullptr, nullptr)) list_ = list;
        else DeleteProcThreadAttributeList(list);
    }
    ~BornIn()
    {
        if (list_) DeleteProcThreadAttributeList(list_);
    }
    BornIn(const BornIn&) = delete;
    BornIn& operator=(const BornIn&) = delete;

    LPPROC_THREAD_ATTRIBUTE_LIST list() const { return list_; }

private:
    HANDLE job_;   // la liste garde son adresse
    std::vector<char> room_;
    LPPROC_THREAD_ATTRIBUTE_LIST list_ = nullptr;
};

}  // namespace

struct Process::Impl {
    HANDLE process = nullptr;
    HANDLE job = nullptr;
    HANDLE readEnd = nullptr;
    HANDLE inputEnd = nullptr;   // côté écriture du tube relié à l'entrée standard de l'enfant
    std::mutex inputMu;          // write() et closeInput() viennent d'un autre thread que read()
    std::mutex killMu;           // kill() aussi, et parfois avant que start() n'ait fini
    bool killed = false;
    std::atomic<bool> waited{false};

    void terminate()   // sous killMu
    {
        if (job) TerminateJobObject(job, 1);
        else if (process) TerminateProcess(process, 1);
    }
};

Process::Process() : impl_(new Impl) {}

Process::~Process()
{
    if (impl_->process && !impl_->waited) {
        kill();
        wait();
    }
    closeInput();
    if (impl_->readEnd) CloseHandle(impl_->readEnd);
    if (impl_->job) CloseHandle(impl_->job);
    if (impl_->process) CloseHandle(impl_->process);
}

bool Process::start(const Command& cmd, std::string& err)
{
    // Un lancement à la fois (0.35 : plusieurs compilateurs tournent ensemble) : entre la création des tubes
    // et le lancement, un autre enfant lancé au même moment en hériterait, et les garderait ouverts.
    const std::lock_guard<std::mutex> spawning(spawnMutex());
    SECURITY_ATTRIBUTES sa;
    sa.nLength = sizeof(sa);
    sa.lpSecurityDescriptor = nullptr;
    sa.bInheritHandle = TRUE;

    HANDLE readEnd = nullptr, writeEnd = nullptr;
    if (!CreatePipe(&readEnd, &writeEnd, &sa, 0)) {
        err = "création du tube impossible";
        return false;
    }
    SetHandleInformation(readEnd, HANDLE_FLAG_INHERIT, 0);
    // Entrée standard vide : l'enfant ne reste jamais bloqué en attente d'une saisie.
    HANDLE nul = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, OPEN_EXISTING, 0, nullptr);
    // Ou reliée à un tube que write() alimente. Le côté écriture reste à l'outil et ne s'hérite pas :
    // sans cela l'enfant en garderait une copie, et ne verrait jamais la fin de la saisie. Si le tube
    // ne peut pas être créé, l'entrée reste vide, comme avant.
    HANDLE inputRead = nullptr, inputWrite = nullptr;
    if (cmd.input == Command::Input::Pipe) {
        if (CreatePipe(&inputRead, &inputWrite, &sa, 0)) {
            SetHandleInformation(inputWrite, HANDLE_FLAG_INHERIT, 0);
        } else {
            inputRead = nullptr;
            inputWrite = nullptr;
        }
    }

    std::wstring line;
    if (!cmd.shellLine.empty()) {
        std::string comspec = getEnv("ComSpec");
        if (comspec.empty()) comspec = "cmd.exe";
        // /s : cmd retire le premier et le dernier guillemet et exécute le reste tel quel.
        line = quoteArg(widen(comspec)) + L" /d /s /c \"" + widen(cmd.shellLine) + L"\"";
    } else {
        line = quoteArg(widen(cmd.exe));
        for (const std::string& a : cmd.args) line += L" " + quoteArg(widen(a));
    }

    std::vector<wchar_t> env;
    if (!cmd.pathPrepend.empty() || !cmd.env.empty()) env = environmentBlock(cmd);
    const std::wstring cwd = widen(cmd.cwd);

    STARTUPINFOEXW si;
    ZeroMemory(&si, sizeof(si));
    si.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
    si.StartupInfo.hStdInput = inputRead ? inputRead : nul;
    si.StartupInfo.hStdOutput = writeEnd;
    si.StartupInfo.hStdError = writeEnd;
    PROCESS_INFORMATION pi;
    ZeroMemory(&pi, sizeof(pi));

    // Créé dans son Job : tuer le Job tue aussi les processus que l'enfant aurait lancés. Et suspendu, pour ne rien exécuter
    // avant d'y être, ni si on l'arrête d'ici là. Un Windows qui refuse de l'y créer est redemandé sans.
    HANDLE job = closingJob();
    const BornIn born(job);
    DWORD lastError = 0;
    const auto create = [&](LPPROC_THREAD_ATTRIBUTE_LIST list) {
        std::vector<wchar_t> buffer(line.begin(), line.end());
        buffer.push_back(L'\0');
        si.lpAttributeList = list;
        si.StartupInfo.cb = list ? sizeof(si) : sizeof(si.StartupInfo);
        const BOOL done = CreateProcessW(nullptr, buffer.data(), nullptr, nullptr, TRUE,
                                         CREATE_NO_WINDOW | CREATE_SUSPENDED | CREATE_UNICODE_ENVIRONMENT | (list ? EXTENDED_STARTUPINFO_PRESENT : 0),
                                         env.empty() ? nullptr : env.data(), cwd.empty() ? nullptr : cwd.c_str(), &si.StartupInfo, &pi);
        lastError = done ? 0 : GetLastError();
        return done != FALSE;
    };
    const bool ok = (born.list() && create(born.list())) || create(nullptr);
    CloseHandle(writeEnd);
    if (nul != INVALID_HANDLE_VALUE) CloseHandle(nul);
    if (inputRead) CloseHandle(inputRead);
    if (!ok) {
        CloseHandle(readEnd);
        if (inputWrite) CloseHandle(inputWrite);
        if (job) CloseHandle(job);
        err = "impossible de lancer « " + (cmd.shellLine.empty() ? cmd.exe : std::string("cmd.exe")) + " » (erreur Windows " +
              std::to_string(static_cast<unsigned long>(lastError)) + ")";
        return false;
    }
    BOOL inside = FALSE;
    if (job && !(IsProcessInJob(pi.hProcess, job, &inside) && inside) && !AssignProcessToJobObject(job, pi.hProcess)) {
        CloseHandle(job);
        job = nullptr;
    }
    impl_->readEnd = readEnd;
    impl_->inputEnd = inputWrite;
    {
        // Un antivirus peut retenir CreateProcessW une demi-minute : arrêté entre-temps, l'enfant meurt suspendu.
        const std::lock_guard<std::mutex> lock(impl_->killMu);
        impl_->process = pi.hProcess;
        impl_->job = job;
        if (impl_->killed) impl_->terminate();
        else ResumeThread(pi.hThread);
    }
    CloseHandle(pi.hThread);
    return true;
}

bool Process::write(const std::string& data)
{
    std::lock_guard<std::mutex> lock(impl_->inputMu);
    if (!impl_->inputEnd) return false;
    std::size_t sent = 0;
    while (sent < data.size()) {
        DWORD n = 0;
        if (!WriteFile(impl_->inputEnd, data.data() + sent, static_cast<DWORD>(data.size() - sent), &n, nullptr) || n == 0) return false;
        sent += static_cast<std::size_t>(n);
    }
    return true;
}

void Process::closeInput()
{
    std::lock_guard<std::mutex> lock(impl_->inputMu);
    if (impl_->inputEnd) CloseHandle(impl_->inputEnd);
    impl_->inputEnd = nullptr;
}

bool Process::read(std::string& chunk)
{
    if (!impl_->readEnd) return false;
    char buf[4096];
    DWORD n = 0;
    if (!ReadFile(impl_->readEnd, buf, sizeof(buf), &n, nullptr) || n == 0) return false;
    chunk.assign(buf, static_cast<std::size_t>(n));
    return true;
}

int Process::wait()
{
    if (!impl_->process) return -1;
    WaitForSingleObject(impl_->process, INFINITE);
    DWORD code = 0;
    GetExitCodeProcess(impl_->process, &code);
    impl_->waited = true;
    return static_cast<int>(code);
}

void Process::kill()
{
    const std::lock_guard<std::mutex> lock(impl_->killMu);
    impl_->killed = true;
    impl_->terminate();
}

void killChildrenOnExit()
{
    // Rien à faire : chaque processus est rattaché à un Job qui le tue à la fermeture (voir start).
}

#else

// ---------------------------------------------------------------------------------------------
// POSIX
// ---------------------------------------------------------------------------------------------

namespace {

// Groupes de processus en cours, lus par le gestionnaire de signal (les atomiques sans verrou sont
// les seules données qu'un gestionnaire peut consulter sans risque).
std::atomic<pid_t> g_running[16];

void track(pid_t pid)
{
    for (auto& slot : g_running) {
        pid_t empty = 0;
        if (slot.compare_exchange_strong(empty, pid)) return;
    }
}

void untrack(pid_t pid)
{
    for (auto& slot : g_running) {
        pid_t expected = pid;
        if (slot.compare_exchange_strong(expected, 0)) return;
    }
}

void onTerminate(int sig)
{
    for (auto& slot : g_running) {
        const pid_t pid = slot.load();
        if (pid > 0) {
            ::kill(-pid, SIGKILL);   // son groupe, avec ses descendants
            ::kill(pid, SIGKILL);    // et lui-même, s'il est resté dans le groupe de l'outil (Input::Inherit)
        }
    }
    ::signal(sig, SIG_DFL);
    ::raise(sig);
}

}  // namespace

void killChildrenOnExit()
{
    for (const int sig : {SIGINT, SIGTERM, SIGHUP}) ::signal(sig, onTerminate);
}

struct Process::Impl {
    pid_t pid = -1;
    int fd = -1;
    int inputFd = -1;        // côté écriture du tube relié à l'entrée standard de l'enfant
    std::mutex inputMu;      // write() et closeInput() viennent d'un autre thread que read()
    std::mutex killMu;       // kill() aussi, et parfois avant que start() n'ait fini
    bool killed = false;
    bool ownGroup = true;    // l'enfant a son groupe de processus (faux avec Input::Inherit)
    std::atomic<bool> waited{false};

    void terminate()   // sous killMu
    {
        if (pid <= 0 || waited) return;
        if (ownGroup) ::kill(-pid, SIGKILL);
        ::kill(pid, SIGKILL);   // lui-même : juste après fork(), il n'a pas encore son groupe
    }
};

Process::Process() : impl_(new Impl) {}

Process::~Process()
{
    if (impl_->pid > 0 && !impl_->waited) {
        kill();
        wait();
    }
    closeInput();
    if (impl_->fd >= 0) ::close(impl_->fd);
}

bool Process::start(const Command& cmd, std::string& err)
{
    // Tout ce qui alloue de la mémoire est préparé avant fork() : entre fork() et exec(), l'enfant
    // d'un programme multi-thread ne doit appeler que des fonctions sûres vis-à-vis des signaux.
    std::vector<std::string> argvStr;
    std::string program;
    if (!cmd.shellLine.empty()) {
        program = "/bin/sh";
        argvStr = {"sh", "-c", cmd.shellLine};
    } else {
        program = cmd.exe;
        if (program.find('/') == std::string::npos) {
            std::string found;
            for (const std::string& dir : split(cmd.pathPrepend, ':')) {
                std::error_code ec;
                const fs::path candidate = toPath(dir) / toPath(program);
                if (!dir.empty() && fs::is_regular_file(candidate, ec)) {
                    found = fromPath(candidate);
                    break;
                }
            }
            if (found.empty()) found = findInPath(program);
            if (found.empty()) {
                err = "programme introuvable : « " + cmd.exe + " »";
                return false;
            }
            program = found;
        }
        argvStr.push_back(cmd.exe);
        argvStr.insert(argvStr.end(), cmd.args.begin(), cmd.args.end());
    }
    std::vector<char*> argv;
    for (std::string& s : argvStr) argv.push_back(&s[0]);
    argv.push_back(nullptr);

    // Son environnement : celui de l'outil, avec les variables de plus de la commande et ses dossiers en tête du PATH.
    std::vector<std::string> envStr;
    for (char** e = environ; e && *e; ++e) envStr.emplace_back(*e);
    const auto set = [&envStr](const std::string& name, const std::string& value, const std::string& separator) {
        for (std::string& entry : envStr) {
            if (entry.compare(0, name.size() + 1, name + "=") != 0) continue;
            entry = name + "=" + value + (separator.empty() ? std::string() : separator + entry.substr(name.size() + 1));
            return;
        }
        envStr.push_back(name + "=" + value);
    };
    for (const auto& variable : cmd.env)
        if (!variable.first.empty()) set(variable.first, variable.second, std::string());
    if (!cmd.pathPrepend.empty()) set("PATH", cmd.pathPrepend, ":");
    std::vector<char*> envp;
    for (std::string& s : envStr) envp.push_back(&s[0]);
    envp.push_back(nullptr);

    // Un lancement à la fois (0.35 : plusieurs compilateurs tournent ensemble) : entre la création des tubes
    // et le moment où l'outil ferme les bouts de l'enfant, un autre enfant lancé au même moment en hériterait,
    // et les garderait ouverts.
    const std::lock_guard<std::mutex> spawning(spawnMutex());
    int out[2];
    int status[2];   // tube « close-on-exec » : reçoit errno si exec échoue
    if (::pipe(out) != 0) {
        err = "création du tube impossible";
        return false;
    }
    if (::pipe(status) != 0) {
        ::close(out[0]);
        ::close(out[1]);
        err = "création du tube impossible";
        return false;
    }
    ::fcntl(status[1], F_SETFD, FD_CLOEXEC);
    // Entrée standard reliée à un tube que write() alimente. Si le tube ne peut pas être créé, elle
    // reste vide.
    int in[2] = {-1, -1};
    if (cmd.input == Command::Input::Pipe && ::pipe(in) != 0) {
        in[0] = -1;
        in[1] = -1;
    }
    // L'enfant qui lit l'entrée de l'outil reste dans son groupe de processus : dans un autre, sa
    // première lecture au clavier le suspendrait (SIGTTIN), le terminal n'écoutant que le groupe
    // de premier plan. Ctrl+C l'atteint alors directement.
    const bool inherit = cmd.input == Command::Input::Inherit;

    const pid_t pid = ::fork();
    if (pid < 0) {
        ::close(out[0]);
        ::close(out[1]);
        ::close(status[0]);
        ::close(status[1]);
        if (in[0] >= 0) ::close(in[0]);
        if (in[1] >= 0) ::close(in[1]);
        err = "fork impossible";
        return false;
    }
    if (pid == 0) {
        if (!inherit) ::setpgid(0, 0);   // groupe de processus propre : kill() arrête aussi les descendants
#ifdef __linux__
        ::prctl(PR_SET_PDEATHSIG, SIGKILL);   // et si l'outil est tué sans préavis, l'enfant l'est aussi
#endif
        int code = 0;
        if (!cmd.cwd.empty() && ::chdir(cmd.cwd.c_str()) != 0) {
            code = errno;
        } else {
            if (in[0] >= 0) {
                ::dup2(in[0], 0);
                ::close(in[0]);
                ::close(in[1]);
            } else if (!inherit) {
                const int devnull = ::open("/dev/null", O_RDONLY);
                if (devnull >= 0) ::dup2(devnull, 0);
            }
            ::dup2(out[1], 1);
            ::dup2(out[1], 2);
            ::close(out[0]);
            ::close(out[1]);
            ::close(status[0]);
            ::execve(program.c_str(), argv.data(), envp.data());
            code = errno;
        }
        const ssize_t ignored = ::write(status[1], &code, sizeof code);
        (void)ignored;
        ::_exit(127);
    }

    {
        // Le système peut le retenir dans execve : arrêté entre-temps, il meurt sans avoir rien exécuté.
        const std::lock_guard<std::mutex> lock(impl_->killMu);
        impl_->pid = pid;
        impl_->ownGroup = !inherit;
        if (impl_->killed) impl_->terminate();
    }
    ::close(out[1]);
    ::close(status[1]);
    if (in[0] >= 0) ::close(in[0]);
    int code = 0;
    ssize_t n;
    do {
        n = ::read(status[0], &code, sizeof code);
    } while (n < 0 && errno == EINTR);
    ::close(status[0]);
    if (n > 0) {
        {
            const std::lock_guard<std::mutex> lock(impl_->killMu);
            ::waitpid(pid, nullptr, 0);
            impl_->pid = -1;
        }
        ::close(out[0]);
        if (in[1] >= 0) ::close(in[1]);
        err = "impossible de lancer « " + cmd.exe + " » : " + std::strerror(code);
        return false;
    }
    ::fcntl(out[0], F_SETFD, FD_CLOEXEC);
    if (in[1] >= 0) ::fcntl(in[1], F_SETFD, FD_CLOEXEC);
    impl_->fd = out[0];
    impl_->inputFd = in[1];
    track(pid);
    return true;
}

bool Process::write(const std::string& data)
{
    std::lock_guard<std::mutex> lock(impl_->inputMu);
    if (impl_->inputFd < 0) return false;
    std::size_t sent = 0;
    while (sent < data.size()) {
        // Un enfant qui a fini ne lit plus : l'écriture échoue (EPIPE) au lieu de tuer l'outil, qui
        // ignore SIGPIPE quand il sert l'éditeur.
        const ssize_t n = ::write(impl_->inputFd, data.data() + sent, data.size() - sent);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return false;
        sent += static_cast<std::size_t>(n);
    }
    return true;
}

void Process::closeInput()
{
    std::lock_guard<std::mutex> lock(impl_->inputMu);
    if (impl_->inputFd >= 0) ::close(impl_->inputFd);
    impl_->inputFd = -1;
}

bool Process::read(std::string& chunk)
{
    if (impl_->fd < 0) return false;
    char buf[4096];
    for (;;) {
        const ssize_t n = ::read(impl_->fd, buf, sizeof buf);
        if (n > 0) {
            chunk.assign(buf, static_cast<std::size_t>(n));
            return true;
        }
        if (n < 0 && errno == EINTR) continue;
        return false;
    }
}

int Process::wait()
{
    if (impl_->pid <= 0) return -1;
    int status = 0;
    pid_t r;
    do {
        r = ::waitpid(impl_->pid, &status, 0);
    } while (r < 0 && errno == EINTR);
    impl_->waited = true;
    untrack(impl_->pid);
    if (r < 0) return -1;
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    if (WIFSIGNALED(status)) return 128 + WTERMSIG(status);
    return -1;
}

void Process::kill()
{
    const std::lock_guard<std::mutex> lock(impl_->killMu);
    impl_->killed = true;
    impl_->terminate();
}

#endif

bool startNew(Process& process, const Command& cmd, std::string& err, const std::function<void(const std::string&)>& tell)
{
    std::mutex mu;
    std::condition_variable news;
    bool back = false;
    std::thread telling([&] {
        std::unique_lock<std::mutex> lock(mu);
        if (!news.wait_for(lock, std::chrono::seconds(5), [&back] { return back; }))
            tell("Le système ne l'a pas encore laissé partir : un antivirus l'examine sans doute, comme tout programme qu'il ne connaît pas. "
                 "Cela peut durer une demi-minute, parfois plus. Une exclusion pour le dossier du workspace, dans ses réglages, devrait l'éviter.");
    });
    const bool started = process.start(cmd, err);
    {
        const std::lock_guard<std::mutex> lock(mu);
        back = true;
    }
    news.notify_all();
    telling.join();
    return started;
}

int runCapture(const Command& cmd, std::string& output)
{
    output.clear();
    Process p;
    std::string err;
    if (!p.start(cmd, err)) {
        output = err;
        return -1;
    }
    std::string chunk;
    while (p.read(chunk)) output += chunk;
    return p.wait();
}

// L'explorateur n'est pas un enfant comme les autres : il doit survivre à l'outil, et rien n'attend
// sa sortie. Il est donc lancé à part, sans tube ni Job.
bool openFolder(const std::string& dir, std::string& err)
{
#if FL_WINDOWS
    // Le chemin est cité : explorer.exe sépare ses options par des virgules et des espaces, qu'un
    // nom de dossier peut contenir. Un chemin Windows ne contient pas de guillemet ; cité, il ne
    // doit pas finir par une barre oblique inverse, qui échapperait le guillemet fermant. Seule la
    // racine d'un lecteur, « C: » suivi d'une barre, finit ainsi : elle est passée telle quelle.
    std::string path = dir;
    const bool root = path.size() <= 3;
    while (!root && path.back() == '\\') path.pop_back();
    std::wstring line = widen(root ? "explorer.exe " + path : "explorer.exe \"" + path + "\"");
    STARTUPINFOW si;
    ZeroMemory(&si, sizeof si);
    si.cb = sizeof si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&pi, sizeof pi);
    if (!CreateProcessW(nullptr, &line[0], nullptr, nullptr, FALSE, 0, nullptr, nullptr, &si, &pi)) {
        err = "Impossible d'ouvrir l'explorateur de fichiers sur « " + dir + " ».";
        return false;
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return true;
#else
    std::string opener = getEnv("FILAIRE_OPENER");
    if (opener.empty()) {
#if defined(__APPLE__)
        opener = "open";
#else
        opener = "xdg-open";
#endif
    }
    std::string exe = opener.find('/') != std::string::npos ? opener : findInPath(opener);
    if (!exe.empty() && ::access(exe.c_str(), X_OK) != 0) exe.clear();
    if (exe.empty()) {
        err = "Aucun explorateur de fichiers à lancer (" + opener + " est introuvable). Le dossier est : " + dir;
        return false;
    }
    const pid_t pid = ::fork();
    if (pid < 0) {
        err = "Impossible de lancer " + opener + ".";
        return false;
    }
    if (pid == 0) {
        // Un petit-fils détaché : il n'est l'enfant de personne et ne laisse pas de processus fantôme.
        if (::fork() == 0) {
            ::setsid();
            const int devnull = ::open("/dev/null", O_RDWR);
            if (devnull >= 0) {
                ::dup2(devnull, 0);
                ::dup2(devnull, 1);
                ::dup2(devnull, 2);
            }
            ::execl(exe.c_str(), exe.c_str(), dir.c_str(), static_cast<char*>(nullptr));
            ::_exit(127);
        }
        ::_exit(0);
    }
    int status = 0;
    while (::waitpid(pid, &status, 0) < 0 && errno == EINTR) {
    }
    return true;
#endif
}

}  // namespace fl
