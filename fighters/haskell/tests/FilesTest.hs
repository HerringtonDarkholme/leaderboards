module FilesTest (tests) where

import Files
import Test.HUnit

tests :: Test
tests =
  "files" ~:
    [ files 1 20 >>= (@?= 0x8540c784)
    , files 9 20 >>= (@?= 0x49280aa7)
    , files 2026 20 >>= (@?= 0xf8275eee)
    ]
