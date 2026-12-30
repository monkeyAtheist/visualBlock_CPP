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
  ctype.h       isdigit, isalpha, toupper…
  errno.h       errno, EINVAL…
  float.h       limites des nombres à virgule
  inttypes.h    PRId64, strtoimax…
  limits.h      INT_MAX, CHAR_BIT…
  locale.h      setlocale
  math.h        sqrt, sin, floor…
  setjmp.h      setjmp, longjmp
  signal.h      signal, raise
  stdarg.h      va_list, va_start, va_end
  stdatomic.h   opérations atomiques
  stdbool.h     bool, true, false
  stddef.h      size_t, NULL, offsetof
  stdint.h      int32_t, uint8_t…
  stdio.h       printf, fopen, fgets…
  stdlib.h      malloc, free, strtol, exit…
  string.h      strlen, memcpy, strcmp…
  time.h        time, clock, strftime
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
  cfloat               limites des nombres à virgule
  charconv             std::from_chars, std::to_chars
  chrono               std::chrono : durées, horloges
  cinttypes            PRId64, std::strtoimax…
  climits              INT_MAX, CHAR_BIT…
  clocale              std::setlocale
  cmath                std::sqrt, std::sin, std::floor…
  complex              std::complex
  condition_variable   std::condition_variable
  csignal              std::signal
  cstdarg              va_list, va_start, va_end
  cstddef              std::size_t, std::byte
  cstdint              std::int32_t, std::uint8_t…
  cstdio               std::printf, std::fopen…
  cstdlib              std::malloc, std::strtol, std::exit…
  cstring              std::strlen, std::memcpy…
  ctime                std::time, std::strftime
  cwchar               std::wprintf, std::wcslen…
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
