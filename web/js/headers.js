// headers.js — les en-têtes qu'un « #include » peut nommer : ceux de la bibliothèque standard du C et du C++, et les plus employés
// de Windows, avec ce qu'on y trouve. La complétion les propose après « #include < » (editor.js). Pur, sans DOM : essayé sous
// Node (tests/code.test.mjs).

// Un groupe : ses en-têtes, un par ligne : son nom, puis ce qu'il apporte.
const table = (text) => text.trim().split('\n').map((line) => {
  const [, name, what] = /^\s*(\S+)\s+(.*)$/.exec(line);
  return [name, what];
});

export const C_HEADERS = table(`
  assert.h      assert
  complex.h     double complex, creal, cabs…
  ctype.h       isdigit, isalpha, toupper…
  errno.h       errno, EINVAL…
  fenv.h        l'arrondi et les exceptions du calcul
  float.h       limites des nombres à virgule
  inttypes.h    PRId64, strtoimax…
  limits.h      INT_MAX, CHAR_BIT…
  locale.h      setlocale
  math.h        sqrt, sin, floor…
  setjmp.h      setjmp, longjmp
  signal.h      signal, raise
  stdalign.h    alignas, alignof
  stdarg.h      va_list, va_start, va_end
  stdatomic.h   opérations atomiques
  stdbool.h     bool, true, false
  stddef.h      size_t, NULL, offsetof
  stdint.h      int32_t, uint8_t…
  stdio.h       printf, fopen, fgets…
  stdlib.h      malloc, free, strtol, exit…
  string.h      strlen, memcpy, strcmp…
  tgmath.h      sqrt, sin… selon le type du nombre
  threads.h     thrd_create, mtx_lock…
  time.h        time, clock, strftime
  uchar.h       char16_t, char32_t, mbrtoc16…
  wchar.h       wprintf, wcslen…
  wctype.h      iswdigit, towupper…
`);

const CPP = table(`
  algorithm            std::sort, std::find, std::min…
  any                  std::any
  array                std::array
  atomic               std::atomic
  bitset               std::bitset
  cassert              assert
  cctype               std::isdigit, std::toupper…
  cerrno               errno
  cfenv                l'arrondi et les exceptions du calcul
  cfloat               limites des nombres à virgule
  charconv             std::from_chars, std::to_chars
  chrono               std::chrono : durées, horloges
  cinttypes            PRId64, std::strtoimax…
  climits              INT_MAX, CHAR_BIT…
  clocale              std::setlocale
  cmath                std::sqrt, std::sin, std::floor…
  complex              std::complex
  condition_variable   std::condition_variable
  csetjmp              setjmp, std::longjmp
  csignal              std::signal
  cstdarg              va_list, va_start, va_end
  cstddef              std::size_t, std::byte
  cstdint              std::int32_t, std::uint8_t…
  cstdio               std::printf, std::fopen…
  cstdlib              std::malloc, std::strtol, std::exit…
  cstring              std::strlen, std::memcpy…
  ctime                std::time, std::strftime
  cuchar               std::mbrtoc16, std::c32rtomb
  cwchar               std::wprintf, std::wcslen…
  cwctype              std::iswdigit, std::towupper…
  deque                std::deque
  exception            std::exception, std::current_exception
  execution            std::execution::par
  filesystem           std::filesystem : chemins, dossiers
  forward_list         std::forward_list
  fstream              std::ifstream, std::ofstream
  functional           std::function, std::bind, std::hash
  future               std::async, std::future, std::promise
  initializer_list     std::initializer_list
  iomanip              std::setw, std::setprecision…
  ios                  std::ios_base, std::hex…
  iosfwd               déclarations des flux
  iostream             std::cout, std::cin, std::cerr
  istream              std::istream
  iterator             std::back_inserter, std::distance…
  limits               std::numeric_limits
  list                 std::list
  locale               std::locale
  map                  std::map, std::multimap
  memory               std::unique_ptr, std::shared_ptr
  memory_resource      std::pmr
  mutex                std::mutex, std::lock_guard
  new                  std::nothrow, std::bad_alloc
  numeric              std::accumulate, std::iota…
  optional             std::optional
  ostream              std::ostream, std::endl
  queue                std::queue, std::priority_queue
  random               std::mt19937, std::uniform_int_distribution…
  ratio                std::ratio
  regex                std::regex, std::regex_match…
  scoped_allocator     std::scoped_allocator_adaptor
  set                  std::set, std::multiset
  shared_mutex         std::shared_mutex
  sstream              std::ostringstream, std::istringstream
  stack                std::stack
  stdexcept            std::runtime_error, std::invalid_argument…
  streambuf            std::streambuf
  string               std::string, std::to_string, std::getline
  string_view          std::string_view
  system_error         std::error_code, std::system_error
  thread               std::thread, std::this_thread
  tuple                std::tuple, std::tie
  type_traits          std::is_same, std::enable_if…
  typeindex            std::type_index
  typeinfo             typeid, std::type_info
  unordered_map        std::unordered_map
  unordered_set        std::unordered_set
  utility              std::pair, std::move, std::swap
  valarray             std::valarray
  variant              std::variant, std::visit
  vector               std::vector
`);

const CPP20 = table(`
  barrier           std::barrier
  bit               std::bit_cast, std::popcount
  compare           std::strong_ordering
  concepts          std::integral, std::same_as…
  coroutine         std::coroutine_handle
  format            std::format
  latch             std::latch
  numbers           std::numbers::pi
  ranges            std::ranges, std::views
  semaphore         std::counting_semaphore
  source_location   std::source_location
  span              std::span
  stop_token        std::stop_token
  syncstream        std::osyncstream
  version           les nouveautés que le compilateur connaît
`);

export const WINDOWS_HEADERS = table(`
  windows.h     l'API de Windows
  winsock2.h    les sockets (avant windows.h)
  ws2tcpip.h    getaddrinfo, inet_pton
  commctrl.h    les contrôles communs
  commdlg.h     les boîtes « Ouvrir » et « Enregistrer sous »
  shellapi.h    ShellExecute, la zone de notification
  shlobj.h      les dossiers de l'utilisateur
  tlhelp32.h    la liste des processus
  psapi.h       la mémoire et les modules d'un processus
  setupapi.h    les périphériques installés
  mmsystem.h    timeBeginPeriod, PlaySound
  conio.h       _getch, _kbhit
  direct.h      _mkdir, _getcwd
  io.h          _open, _access
  process.h     _beginthreadex, _spawn
`);

// Ceux d'un fichier : [nom, ce qu'il apporte], du C ou du C++, selon la norme du projet.
export function headersFor({ c = false, standard = 'c++17' } = {}) {
  return [...(c ? C_HEADERS : [...CPP, ...(standard === 'c++17' ? [] : CPP20)]), ...WINDOWS_HEADERS];
}

// --- Ce qu'un en-tête demande de plus que le compilateur ---------------------------------------------------

const names = (text) => text.trim().split(/\s+/);
const NEWER = {
  'C++20': CPP20.map(([name]) => name),
  'C++23': names('expected flat_map flat_set generator mdspan print spanstream stacktrace stdfloat'),
  'C++26': names('contracts debugging hazard_pointer hive inplace_vector linalg meta rcu simd text_encoding'),
  C23: names('stdbit.h stdckdint.h'),
};
// Les en-têtes de Linux et de macOS que MinGW-w64 n'a pas ; un « / » final : tout un dossier.
const NOT_WINDOWS = names(`arpa/ netinet/ linux/ sys/socket.h sys/mman.h sys/ioctl.h sys/wait.h sys/select.h sys/un.h sys/epoll.h sys/eventfd.h sys/signalfd.h
  sys/timerfd.h sys/inotify.h netdb.h ifaddrs.h termios.h poll.h syslog.h dlfcn.h glob.h regex.h fnmatch.h libudev.h`);
const ONLY_WINDOWS = [...WINDOWS_HEADERS.map(([name]) => name), 'libloaderapi.h', 'wlanapi.h'];
const WINDOWS_LIBS = {
  __proto__: null,
  'winsock2.h': 'ws2_32', 'ws2tcpip.h': 'ws2_32', 'mmsystem.h': 'winmm', 'commctrl.h': 'comctl32', 'psapi.h': 'psapi', 'setupapi.h': 'setupapi', 'wlanapi.h': 'wlanapi', 'shlobj.h': 'ole32',
};
// Les autres bibliothèques : le début de leurs en-têtes, leur nom, ce qui se lie (« - » : rien, elles tiennent dans leurs en-têtes).
const LIBRARIES = table(`
  curl/         libcurl : curl
  sqlite3.h     SQLite : sqlite3
  jansson.h     Jansson : jansson
  json-c/       json-c : json-c
  cJSON.h       cJSON : cjson
  zlib.h        zlib : z
  lz4.h         LZ4 : lz4
  archive       libarchive : archive
  hidapi/       HIDAPI : hidapi
  libusb        libusb : usb-1.0
  openssl/      OpenSSL : ssl, crypto
  expat.h       Expat : expat
  libxml/       libxml2 : xml2
  uuid/         libuuid : uuid
  ini.h         inih : inih
  boost/        Boost : -
  nlohmann/     nlohmann/json : -
  httplib.h     cpp-httplib : -
  toml++/       toml++ : -
  gtest/        GoogleTest : gtest
  catch2/       Catch2 : Catch2Main, Catch2
`).map(([start, what]) => [start, ...what.split(' : ')]);

// Ceux dont on ne peut pas compter sur la présence.
const DOUBTFUL = {
  __proto__: null,
  'threads.h': ['Selon le compilateur', '<threads.h> est facultatif depuis le C11, et bien des MinGW-w64 ne l\'ont pas ; <pthread.h>, lui, y est.'],
  scope: ['Pas dans la norme', '<scope> n\'est dans aucune norme du C++. g++ en a une version d\'essai, <experimental/scope>, où ces classes sont dans std::experimental.'],
};

const YEAR = (standard) => Number(/\d+$/.exec(standard || '')?.[0] || 17);
const starts = (list) => (name) => list.some((x) => (x.endsWith('/') ? name.startsWith(x) : name === x));

// [quelques mots, l'explication] ; null : rien de plus, ou un en-tête qu'on ne connaît pas. standard : la norme du projet ;
// windows : la machine où l'on compile en est une.
export function headerNote(name, { standard = 'c++17', windows = false } = {}) {
  if (DOUBTFUL[name]) return DOUBTFUL[name];
  for (const [norm, list] of Object.entries(NEWER)) {
    if (!list.includes(name) || (norm.startsWith('C++') && YEAR(standard) >= YEAR(norm))) continue;
    return [`Demande le ${norm}`, `<${name}> est arrivé avec le ${norm}.${norm.startsWith('C++') ? ` Ce projet se compile en ${standard.toUpperCase()} : sa norme se choisit dans ses options.` : ''}`];
  }
  if (ONLY_WINDOWS.includes(name)) {
    if (!windows) return ['Sous Windows seulement', `<${name}> est un en-tête de Windows : ce code ne se compile que pour lui.`];
    return WINDOWS_LIBS[name] ? [`À lier : ${WINDOWS_LIBS[name]}`, `Ce qu'apporte <${name}> est dans la bibliothèque ${WINDOWS_LIBS[name]}, à donner à l'éditeur de liens dans les options du projet.`] : null;
  }
  if (starts(NOT_WINDOWS)(name)) return ['Pas sous Windows', `<${name}> est un en-tête de Linux et de macOS : MinGW-w64 ne l'a pas.`];
  if (/^Q[A-Z]\w*$|^Qt/.test(name)) {
    return ['Vient avec Qt', `<${name}> vient avec Qt, à installer. Dans les options du projet : ses dossiers d'en-têtes, et ses bibliothèques. Une classe qui porte Q_OBJECT demande aussi l'outil moc, que Filaire ne lance pas.`];
  }
  const other = LIBRARIES.find(([start]) => name.startsWith(start));
  if (!other) return null;
  return [`Vient avec ${other[1]}`, `<${name}> vient avec ${other[1]}, à installer. Dans les options du projet : son dossier d'en-têtes${other[2] === '-' ? ' ; rien n\'est à lier.' : `, et ${other[2]} parmi les bibliothèques à lier.`}`];
}
