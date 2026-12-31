#include "console.h"

#ifdef _WIN32
#include <windows.h>
#endif

namespace display {

void useUtf8()
{
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
#endif
}

}  // namespace display
