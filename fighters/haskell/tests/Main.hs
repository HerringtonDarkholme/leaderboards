module Main (main) where

import Base64Test qualified
import BigintTest qualified
import CsvTest qualified
import DatesTest qualified
import DigestTest qualified
import FilesTest qualified
import JsonTest qualified
import LifeTest qualified
import LruTest qualified
import MarkdownTest qualified
import MatrixTest qualified
import MixTest qualified
import NbodyTest qualified
import ParseTest qualified
import RegexTest qualified
import RouteTest qualified
import ShapesTest qualified
import SieveTest qualified
import SnapshotsTest qualified
import SortTest qualified
import SqueezeTest qualified
import Test.HUnit (Test (TestList), runTestTTAndExit)
import TreesTest qualified
import VmTest qualified
import WordsTest qualified

main :: IO ()
main =
  runTestTTAndExit $
    TestList
      [ Base64Test.tests
      , BigintTest.tests
      , CsvTest.tests
      , DatesTest.tests
      , DigestTest.tests
      , FilesTest.tests
      , JsonTest.tests
      , LifeTest.tests
      , LruTest.tests
      , MarkdownTest.tests
      , MatrixTest.tests
      , MixTest.tests
      , NbodyTest.tests
      , ParseTest.tests
      , RegexTest.tests
      , RouteTest.tests
      , ShapesTest.tests
      , SieveTest.tests
      , SnapshotsTest.tests
      , SortTest.tests
      , SqueezeTest.tests
      , TreesTest.tests
      , VmTest.tests
      , WordsTest.tests
      ]
