Vagrant.configure("2") do |config|
  config.vm.box = "ubuntu/jammy64"

  # Memoria RAM configurable mediante VM_MEM (1024 MB por defecto)
  vm_mem = ENV.fetch("VM_MEM", "1024").to_i

  config.vm.provider "virtualbox" do |vb|
    vb.memory = vm_mem
    vb.cpus = 1
  end

  # Nodo Espejo 1
  config.vm.define "nodo1" do |n1|
    n1.vm.hostname = "nodo1"
    n1.vm.network "private_network", ip: "192.168.56.11"
    n1.vm.provision "shell",
      path: "scripts/provision-nodo.sh",
      args: ["nodo1", "1", "1", "192.168.56.12"]
  end

  # Nodo Espejo 2
  config.vm.define "nodo2" do |n2|
    n2.vm.hostname = "nodo2"
    n2.vm.network "private_network", ip: "192.168.56.12"
    n2.vm.provision "shell",
      path: "scripts/provision-nodo.sh",
      args: ["nodo2", "2", "2", "192.168.56.11"]
  end

  # Balanceador de carga (HAProxy)
  config.vm.define "balanceador" do |bal|
    bal.vm.hostname = "balanceador"
    bal.vm.network "private_network", ip: "192.168.56.10"
    bal.vm.provision "shell",
      path: "scripts/provision-balanceador.sh"
  end
end
