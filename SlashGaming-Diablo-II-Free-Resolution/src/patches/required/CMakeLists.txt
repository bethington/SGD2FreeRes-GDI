target_sources(${PROJECT_NAME}
    PRIVATE
        "required_patches.cc"
        "required_patches.hpp"
)

add_subdirectory(d2client)
add_subdirectory(d2gdi)
add_subdirectory(d2gfx)
add_subdirectory(d2win)
