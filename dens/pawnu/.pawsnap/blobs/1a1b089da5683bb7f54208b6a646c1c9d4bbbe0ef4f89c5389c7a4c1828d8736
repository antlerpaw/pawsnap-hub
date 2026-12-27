{
  description = "PawNU - original core utilities by Antler & Paw Labs, no GNU code";

  inputs.nixpkgs.url = "https://flakehub.com/f/NixOS/nixpkgs/0.1";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
      forAllSystems = nixpkgs.lib.genAttrs systems;
    in
    {
      packages = forAllSystems (system:
        let pkgs = import nixpkgs { inherit system; };
        in {
          default = pkgs.stdenv.mkDerivation {
            pname = "pawnu";
            version = "0.3.0";
            src = self;
            buildInputs = [ pkgs.zlib ];
            installPhase = ''
              runHook preInstall
              make install PREFIX=$out
              runHook postInstall
            '';
            doCheck = true;
            checkTarget = "test";
            meta = {
              description = "PawNU - 85 original core utilities in one multicall binary";
              homepage = "https://github.com/antlerpaw/pawnu";
              mainProgram = "pawnu";
            };
          };
        });

      apps = forAllSystems (system: {
        default = {
          type = "app";
          program = "${self.packages.${system}.default}/bin/pawnu";
        };
      });

      devShells = forAllSystems (system:
        let pkgs = import nixpkgs { inherit system; };
        in { default = pkgs.mkShell { packages = [ pkgs.gnumake pkgs.zlib ]; }; });
    };
}
