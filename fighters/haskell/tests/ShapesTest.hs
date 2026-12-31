module ShapesTest (tests) where

import Shapes
import Test.HUnit

tests :: Test
tests =
  "shapes" ~:
    [ shapes 1 2000 @?= 0xe1c9c808
    , shapes 9 2000 @?= 0xf7de4a34
    , shapes 2026 2000 @?= 0x76c67dff
    ]
