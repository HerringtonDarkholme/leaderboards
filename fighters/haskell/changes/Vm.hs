module Vm (vm) where

import Control.Monad.ST (ST, runST)
import Data.Vector (Vector, (!))
import Data.Vector qualified as V
import Data.Vector.Unboxed.Mutable (STVector)
import Data.Vector.Unboxed.Mutable qualified as M
import Kit

program :: String
program =
  "get 0 push 1664525 mul push 1013904223 add set 0 \
  \get 0 push 13 shr push 255 and set 2 \
  \get 2 load get 0 xor push 5 rot get 2 store \
  \get 1 get 2 load add set 1 \
  \get 3 push 4294967295 add set 3 \
  \get 3 jump 0 halt"

data Op
  = Push !Word32
  | Get !Int
  | Set !Int
  | Load
  | Store
  | Math !(Word32 -> Word32 -> Word32)
  | Jump !Int
  | Halt

assemble :: [String] -> [Op]
assemble = \case
  "push" : n : rest -> Push (read n) : assemble rest
  "get" : n : rest -> Get (read n) : assemble rest
  "set" : n : rest -> Set (read n) : assemble rest
  "jump" : n : rest -> Jump (read n) : assemble rest
  "load" : rest -> Load : assemble rest
  "store" : rest -> Store : assemble rest
  "add" : rest -> Math (+) : assemble rest
  "mul" : rest -> Math (*) : assemble rest
  "xor" : rest -> Math (.^.) : assemble rest
  "and" : rest -> Math (.&.) : assemble rest
  "shr" : rest -> Math (\a b -> a .>>. fromIntegral b) : assemble rest
  "rot" : rest -> Math (\a b -> rotateL a (fromIntegral b)) : assemble rest
  "halt" : rest -> Halt : assemble rest
  [] -> []
  other : _ -> error ("no such instruction: " ++ other)

execute :: Vector Op -> STVector s Word32 -> STVector s Word32 -> ST s Word32
execute code slots memory = go 0 []
  where
    go at stack = case (code ! at, stack) of
      (Push n, _) -> next (n : stack)
      (Get slot, _) -> M.read slots slot >>= next . (: stack)
      (Set slot, a : rest) -> M.write slots slot a >> next rest
      (Load, a : rest) -> M.read memory (fromIntegral a) >>= next . (: rest)
      (Store, a : b : rest) -> M.write memory (fromIntegral a) b >> next rest
      (Math f, b : a : rest) -> let !c = f a b in next (c : rest)
      (Jump to, a : rest) -> if a == 0 then next rest else go to rest
      (Halt, _) -> M.read slots 1
      _ -> error "the stack is empty"
      where
        next = go (at + 1)

vm :: Word32 -> Int -> Word32
vm seed loops = runST do
  slots <- M.replicate 4 0
  M.write slots 0 seed
  M.write slots 3 (fromIntegral loops)
  memory <- M.replicate 256 0
  execute (V.fromList (assemble (words program))) slots memory
