module WordsTest (tests) where

import Words
import Test.HUnit

tests :: Test
tests =
  "words" ~:
    [ wordCount 1 100 @?= 0x2cf3dbba
    , wordCount 9 100 @?= 0xb3284208
    , wordCount 2026 100 @?= 0xd96834a6
    ]
