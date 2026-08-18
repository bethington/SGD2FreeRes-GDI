/**
 * SlashGaming Diablo II Free Resolution
 * Copyright (C) 2019-2024  Mir Drualga
 *
 * This file is part of SlashGaming Diablo II Free Resolution.
 *
 *  This program is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU Affero General Public License as published
 *  by the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 *
 *  This program is distributed in the hope that it will be useful,
 *  but WITHOUT ANY WARRANTY; without even the implied warranty of
 *  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 *  GNU Affero General Public License for more details.
 *
 *  You should have received a copy of the GNU Affero General Public License
 *  along with this program.  If not, see <http://www.gnu.org/licenses/>.
 *
 *  Additional permissions under GNU Affero General Public License version 3
 *  section 7
 *
 *  If you modify this Program, or any covered work, by linking or combining
 *  it with Diablo II (or a modified version of that game and its
 *  libraries), containing parts covered by the terms of Blizzard End User
 *  License Agreement, the licensors of this Program grant you additional
 *  permission to convey the resulting work. This additional permission is
 *  also extended to any combination of expansions, mods, and remasters of
 *  the game.
 *
 *  If you modify this Program, or any covered work, by linking or combining
 *  it with any Graphics Device Interface (GDI), DirectDraw, Direct3D,
 *  Glide, OpenGL, or Rave wrapper (or modified versions of those
 *  libraries), containing parts not covered by a compatible license, the
 *  licensors of this Program grant you additional permission to convey the
 *  resulting work.
 *
 *  If you modify this Program, or any covered work, by linking or combining
 *  it with any library (or a modified version of that library) that links
 *  to Diablo II (or a modified version of that game and its libraries),
 *  containing parts not covered by a compatible license, the licensors of
 *  this Program grant you additional permission to convey the resulting
 *  work.
 */

#include "game_resolution.hpp"

#include <array>
#include <algorithm>
#include <mutex>
#include <set>
#include <utility>

#include <mdc/error/exit_on_error.hpp>
#include <mdc/wchar_t/filew.h>
#include <sgd2mapi.hpp>
#include "../config.hpp"
#include "../compile_time_switch.hpp"
#include "checksum_hash.h"

namespace sgd2fr {
namespace {

using Ipv4HashResolutionTableEntry = std::pair<
    std::string_view,
    std::vector<Resolution>>;

struct Ipv4HashResolutionTableEntryCompareKey {
  constexpr bool operator()(
      const Ipv4HashResolutionTableEntry& entry1,
      const Ipv4HashResolutionTableEntry& entry2
  ) noexcept {
    return entry1.first < entry2.first;
  }

  constexpr bool operator()(
      const Ipv4HashResolutionTableEntry::first_type& key,
      const Ipv4HashResolutionTableEntry& entry
  ) noexcept {
    return key < entry.first;
  }

  constexpr bool operator()(
      const Ipv4HashResolutionTableEntry& entry,
      const Ipv4HashResolutionTableEntry::first_type& key
  ) noexcept {
    return entry.first < key;
  }
};

static const std::vector<Resolution>& GetResolutionsFromIpV4(
    std::string_view ipv4_address) {
  // Warning: This needs to be sorted lexicographically!
  static const Ipv4HashResolutionTableEntry kSortedIpv4ResolutionTable[] = {

      // timer's server (old)
      Ipv4HashResolutionTableEntry(
          "1EF04EB4585C6521BDD6F644D0AB3D2020EC4600",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 },
          }),

      // ptr.diablo09.com (old)
      Ipv4HashResolutionTableEntry(
          "22A3E5D23BD68EED6A8163EB1F17F0A74EA3D119",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 }
          }),

      // Rebirth D2
      Ipv4HashResolutionTableEntry(
          "3F37A6BE5E02055D3E57D45353338FFD0EFA58BC",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1024, 768 },
            { 1068, 600 },
            { 1280, 768 }
          }),

      // timer's server
      Ipv4HashResolutionTableEntry(
          "44EBC5EE6B0C2D5474233AD3370161FA5CFE560D",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 },
          }),

      // Diablo II Evolution
      Ipv4HashResolutionTableEntry(
          "4A0C205D82F5A1089606505350B5096829E9182C",
          {
            kResolution800x600,
            { 1068, 600 },
            { 1280, 720 }
          }),

      // Vahsify's "The Fury Within 1.02"
      Ipv4HashResolutionTableEntry(
          "4B3B6D3727A0004E04DFF49E41D497C001C7DFCF",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 }
          }),

      // ptr.diablo09.com
      Ipv4HashResolutionTableEntry(
          "4FEE7F8C74CB7EC0096D8653ED9D964EBEBBBDA2",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 }
          }),

      // Firesnake's ESR
      Ipv4HashResolutionTableEntry(
          "70C115B399B78827EEA39A045129771230C28F36",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1024, 768 },
            { 1068, 600 },
            { 1280, 720 }
          }),

      // Casual Nostalgia
      Ipv4HashResolutionTableEntry(
          "7233C41BD36281AD8D0251D74F5E84984F35AC3E",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1024, 768 },
            { 1068, 600 }
          }),

      // D2infinitum
      Ipv4HashResolutionTableEntry(
          "746F9216D84745B78A9777E3A8FC27B20A1C8C51",
          {
            kResolution640x480,
            kResolution800x600,
            { 1068, 600 }
          }),

      // Firesnake's ESR (beta)
      Ipv4HashResolutionTableEntry(
          "830C87608053315439D453BC28B75EE7B4DA73C9",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1024, 768 },
            { 1068, 600 },
            { 1280, 720 }
          }),

      // ip.d2lod.net
      Ipv4HashResolutionTableEntry(
          "8FD8A2923B012C29A1427B3972B16752AFB8FF0F",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1024, 768 },
            { 1068, 600 }
          }),

      // realm.diablo09.com
      Ipv4HashResolutionTableEntry(
          "9A2517D7A8CC25A05F76C263DB923725157CC275",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 }
          }),

      // Project Diablo 2
      Ipv4HashResolutionTableEntry(
          "AB3C21D075AFC5B3A07EEF579576454D89C998E4",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 }
          }),

      // ZombiesRUs
      Ipv4HashResolutionTableEntry(
          "B0DE98F5C01859485AD9DE0902AC929AAE8FFEA4",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 }
          }),

      // Diablo2Online
      Ipv4HashResolutionTableEntry(
          "B754F27105498EACFAFE10B5B4C48C2C572B64F1",
          {
            kResolution640x480,
            kResolution800x600,
            // Do not add 856x480, by WOLF's request
            { 1068, 600 }
          }),

      // play.slashdiablo.net
      Ipv4HashResolutionTableEntry(
          "C311F388012034C4ACB91AC573965302CF5711E0",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 }
          }),

      // evnt.slashdiablo.net
      Ipv4HashResolutionTableEntry(
          "E1625F180F649ED2E4C98B4210012B6C52D9361F",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 }
          }),

      // NOWD
      Ipv4HashResolutionTableEntry(
          "E1E7602929238D53EC59F7F4DF4F497BFCA3C4BC",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 }
          }),

      // evnt.slashdiablo.net (old)
      Ipv4HashResolutionTableEntry(
          "F067533C94707F1DE2DBB0AFA1334F8EBE276450",
          {
            kResolution640x480,
            kResolution800x600,
            { 856, 480 },
            { 1068, 600 }
          }),

      // 1.09 DiabloFans
      Ipv4HashResolutionTableEntry(
          "FCCB6017F496BD14AB7281E963E969D94C176568",
          {
            kResolution800x600,
            { 1024, 768 },
            { 1244, 700 }
          })
  };

  enum {
    kSortedIpv4ResolutionTableCount =
        sizeof(kSortedIpv4ResolutionTable)
            / sizeof(kSortedIpv4ResolutionTable[0])
  };

  static const std::vector default_resolutions = {
    kResolution640x480,
    kResolution800x600
  };

  char sha1_str[Sha1_kLength + 1];
  Sha1_GenerateHash(sha1_str, ipv4_address.data(), ipv4_address.length());

  const Ipv4HashResolutionTableEntry* table_begin =
      &kSortedIpv4ResolutionTable[0];
  const Ipv4HashResolutionTableEntry* table_end =
      &kSortedIpv4ResolutionTable[kSortedIpv4ResolutionTableCount];
  ::std::pair search_range = ::std::equal_range(
      table_begin,
      table_end,
      sha1_str,
      Ipv4HashResolutionTableEntryCompareKey()
  );

  if (search_range.first == table_end
      || search_range.first == search_range.second) {
    return default_resolutions;
  }

  return search_range.first->second;
}

const std::vector<Resolution>& SelectLocalOrOnlineResolutions() {
  if (d2::d2client::GetGameType() == ::d2::ClientGameType::kBattleNetJoin) {
    return GetResolutionsFromIpV4(d2::bnclient::GetGatewayIpV4Address());
  } else {
    return config::GetIngameResolutions();
  }
}

const std::set<Resolution>& GetStandardResolutions() {
  static std::once_flag init_once_flag;
  static std::set<Resolution> standard_resolutions;

  std::call_once(
      init_once_flag,
      [=] () {
        DEVMODEW dev_mode;
        dev_mode.dmSize = sizeof(dev_mode);

        for (DWORD i = 0; EnumDisplaySettingsW(nullptr, i, &dev_mode); i += 1) {
          Resolution resolution = {
            static_cast<int>(dev_mode.dmPelsWidth),
            static_cast<int>(dev_mode.dmPelsHeight)
          };
          standard_resolutions.insert(resolution);
        }
      }
  );

  return standard_resolutions;
}

const std::vector<Resolution>& GetNonCrashingIngameResolutions() {
  static std::mutex check_mutex;
  static std::unique_ptr init_once_flag = std::make_unique<std::once_flag>();
  static ::d2::ClientGameType selected_game_type =
      ::d2::d2client::GetGameType();
  static std::vector<Resolution> non_crashing_ingame_resolutions;
  static ::std::string gateway_ipv4_address;

  std::lock_guard lock(check_mutex);

  if (selected_game_type != ::d2::d2client::GetGameType()
      || gateway_ipv4_address != ::d2::bnclient::GetGatewayIpV4Address()) {
    init_once_flag = std::make_unique<std::once_flag>();
  }

  std::call_once(
      *init_once_flag,
      [&] () {
        const std::vector<Resolution>& selected_ingame_resolutions =
            SelectLocalOrOnlineResolutions();

        // GDI-ONLY BUILD. Upstream narrowed this list to the standard
        // resolutions under Direct3D, and under DirectDraw when neither a
        // CnC-DDraw nor a D2GL wrapper was in front of it, because a
        // non-standard resolution crashes those renderers. This build supports
        // neither video mode, so there is nothing to trim.
        //
        // Its DirectDraw half also called ddraw_version::GetRunning(), which
        // reads the version resource of "ddraw.dll" by bare filename. That
        // does NOT fail on an install like this one where the wrapper has been
        // deleted -- the name resolves through the loader search path to
        // Windows' own ddraw.dll in SysWOW64 (measured: 1812 bytes of version
        // info with no ddraw.dll anywhere on the search path but the system
        // one), so it would have answered kWindowsDefault. Not a crash: just a
        // GDI-only build asking, at runtime, which DirectDraw wrapper is in
        // front of a renderer it cannot use.
        //
        // That question was the last live caller of ddraw_version ->
        // file_string -> file_version -> glide3x_version, which is why those
        // six files and their D2DX/D2GL/cnc-ddraw detection strings were still
        // being compiled into a DLL that can never act on them.
        non_crashing_ingame_resolutions = selected_ingame_resolutions;

        selected_game_type = ::d2::d2client::GetGameType();
        gateway_ipv4_address = ::d2::bnclient::GetGatewayIpV4Address();
      }
  );

  return non_crashing_ingame_resolutions;
}

} // namespace

const Resolution kResolution640x480 = { 640, 480 };
const Resolution kResolution800x600 = { 800, 600 };

std::size_t GetMinConfigResolutionId() {
  return GetNonCrashingIngameResolutions().at(0) == kResolution640x480
      ? 0
      : 1;
}

std::size_t GetMaxConfigResolutionId() {
  return GetNumIngameResolutions() + GetMinConfigResolutionId();
}

std::size_t GetMinIngameResolutionId() {
  return GetNonCrashingIngameResolutions().at(0) == kResolution640x480
      ? 0
      : 2;
}

std::size_t GetMaxIngameResolutionId() {
  return GetNumIngameResolutions() + GetMinIngameResolutionId();
}

std::size_t GetNumIngameResolutions() {
  return GetNonCrashingIngameResolutions().size();
}

Resolution GetIngameResolutionFromId(std::size_t id) {
  if (id == 0) {
    return kResolution640x480;
  } else if (id == 1) {
    return config::GetMainMenuResolution();
  }

  const auto& ingame_resolutions = GetNonCrashingIngameResolutions();

  std::size_t ingame_resolution_index = (GetMinIngameResolutionId() == 0)
      ? id - 1
      : id - 2;

  // CLAMP, DO NOT THROW. The id comes from the GAME -- D2GFX's ResolutionMode
  // global, read by nine call sites that all run in a world and none at the
  // menu -- while the list comes from a config file a human edits. Those two
  // are not bound to each other, so a game asking for a mode the config does
  // not describe must get the nearest one it does, not take the process down.
  //
  // With a single "Ingame Resolutions" entry the only legal id is 2, so the
  // first id of 3 indexed one past the end of a size-1 vector and .at() threw.
  //
  // MEASURED 2026-08-18 on LoD 1.09d, a container member under Wine:
  //
  //     wine: Call from 7B010BE6 to unimplemented function
  //           msvcp140.dll.?_Throw_Cpp_error@std@@YAXH@Z, aborting
  //
  // The process died at character creation with no fault, no dialog and no
  // crash report -- Wine cannot complete the throw, so from outside it looks
  // like a clean exit, which is why it read as "the mod does not support this
  // version" for so long. It supports it fine. Duplicating the config entry
  // made that same member survive 6,923 frames, which is what found this line.
  //
  // An EMPTY list still has nothing to answer with, so that keeps throwing --
  // there is no nearest entry to clamp to, and inventing one would be the
  // silent-wrong-answer this whole file avoids.
  if (!ingame_resolutions.empty()
      && ingame_resolution_index >= ingame_resolutions.size()) {
    ingame_resolution_index = ingame_resolutions.size() - 1;
  }

  return ingame_resolutions.at(ingame_resolution_index);
}

bool IsStandardResolution(const Resolution& resolution) {
  return GetStandardResolutions().contains(resolution);
}

Resolution GetVideoModeDisplayResolution() {
  ::d2::VideoMode running_video_mode = ::d2::d2gfx::GetVideoMode();

  switch (running_video_mode) {
    case ::d2::VideoMode::kGdi:
      return {
        ::d2::d2gdi::GetBitBlockWidth(),
        ::d2::d2gdi::GetBitBlockHeight()
      };

    // GDI-ONLY BUILD. The DirectDraw, Glide and Direct3D cases are gone
    // along with their patch groups: asking d2ddraw/d2glide/d2direct3d for a
    // display size is what forces those libraries to be loaded, and not
    // needing them present is the entire point of this fork.
    //
    // They fall through to the mapping error below, which reports the video
    // mode that was actually selected. That is the right outcome -- a build
    // that cannot patch a renderer must not pretend to support it.
    default:
      ::mdc::error::ExitOnConstantMappingError(
          __FILEW__, __LINE__, static_cast<int>(running_video_mode));

      return { 0, 0 };
  }
}

unsigned int GetSourceInventoryArrangeMode() {
  static constexpr unsigned int kDefaultSourceInventoryArrangeMode =
      (kIsSourceInventoryArrange800)
          ? 1
          : 0;

  unsigned int resolution_mode = ::d2::d2gfx::GetResolutionMode();

  Resolution resolution = GetIngameResolutionFromId(resolution_mode);

  if (resolution == kResolution640x480) {
    return 0;
  } else if (resolution == kResolution800x600) {
    return 1;
  } else {
    return kDefaultSourceInventoryArrangeMode;
  }
}

Resolution GetSourceInventoryArrangeResolution() {
  unsigned int resolution_mode = ::d2::d2gfx::GetResolutionMode();

  Resolution current_resolution = GetIngameResolutionFromId(resolution_mode);

  if (current_resolution == kResolution640x480) {
    return kResolution640x480;
  } else if (current_resolution == kResolution800x600) {
    return kResolution800x600;
  }

  if constexpr (kIsSourceInventoryArrange800) {
    return kResolution800x600;
  } else {
    return kResolution640x480;
  }
}

} // namespace sgd2fr
